"""
Card Detection Service
Finds a trading card in a photo with OpenCV and returns a deskewed portrait crop.
"""

import base64
import io
import logging
from typing import Any, Dict, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


class CardDetectionService:
    """
    Looks for card-shaped quadrilaterals in several binary views of the photo
    (Canny edges, Otsu threshold and its inverse) and keeps the largest one that:
    - has card proportions,
    - covers a plausible share of the photo (not a speck, not the photo frame itself),
    - is fully inside the photo (a cut-off card can't be graded).
    """

    WORK_SIZE = 800  # longest side used for the search; the crop uses full resolution

    def __init__(self):
        self.min_area_ratio = 0.08  # card must cover at least 8% of the photo
        self.max_area_ratio = 0.92  # anything bigger is the photo frame
        self.aspect_ratio_range = (0.55, 0.85)  # short side / long side
        self.expected_aspect_ratio = 0.714  # 2.5 x 3.5 in standard card
        self.border_margin = 0.005  # corners this close to the photo edge mean "cut off"

    async def detect_card(self, image_bytes: bytes) -> Dict[str, Any]:
        """Detect the card; return boundaries, tilt, quality and the deskewed crop."""
        img_array = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
        gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)

        h, w = gray.shape
        scale = min(1.0, self.WORK_SIZE / max(h, w))
        small = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA) if scale < 1 else gray

        found = self._find_card_quad(small)
        if found is None:
            logger.info("[CardDetection] No card-shaped region found")
            return self._failed_detection()
        quad, method = found
        quad = self._order_corners(quad / scale)

        crop = self._warp(img_array, quad)
        x, y, bw, bh = cv2.boundingRect(quad.astype(np.int32))
        contour = quad.astype(np.int32).reshape(-1, 1, 2)
        confidence = self._calculate_confidence(contour, img_array)
        quality_score = self._assess_quality(crop, gray)
        logger.info(f"[CardDetection] {method}: card at ({x},{y}) {bw}x{bh}, crop {crop.shape[1]}x{crop.shape[0]}")

        return {
            "detected": True,
            "confidence": float(confidence),
            "boundaries": {"x": int(x), "y": int(y), "width": int(bw), "height": int(bh)},
            "centered_crop": self._image_to_base64(crop),
            "crop_image": crop,  # np.ndarray; internal, never serialized
            "quality_score": float(quality_score),
            "tilt_angle": float(self._tilt_angle(quad)),
            "method": method,
        }

    def _failed_detection(self) -> Dict[str, Any]:
        return {
            "detected": False,
            "confidence": 0.0,
            "boundaries": None,
            "centered_crop": None,
            "crop_image": None,
            "quality_score": 0.0,
            "tilt_angle": 0.0,
        }

    # -- search ---------------------------------------------------------------

    def _binary_views(self, gray: np.ndarray):
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)

        median = float(np.median(blurred))
        canny = cv2.Canny(blurred, int(max(0, 0.66 * median)), int(min(255, 1.33 * median)))
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        canny = cv2.morphologyEx(canny, cv2.MORPH_CLOSE, kernel, iterations=2)
        yield "canny", canny

        _, otsu = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        otsu = cv2.morphologyEx(otsu, cv2.MORPH_OPEN, kernel, iterations=1)
        yield "otsu", otsu  # light card on dark background
        yield "otsu_inv", cv2.bitwise_not(otsu)  # dark card on light background

    def _find_card_quad(self, gray: np.ndarray) -> Optional[Tuple[np.ndarray, str]]:
        best, best_area, best_method = None, 0.0, ""
        for method, binary in self._binary_views(gray):
            contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                quad = self._as_card_quad(contour, gray.shape)
                if quad is None:
                    continue
                area = cv2.contourArea(quad.astype(np.float32))
                if area > best_area:
                    best, best_area, best_method = quad, area, method
        return (best, best_method) if best is not None else None

    def _as_card_quad(self, contour, shape) -> Optional[np.ndarray]:
        """Return the contour as 4 corner points if it plausibly is a whole card, else None."""
        h, w = shape[:2]
        area = cv2.contourArea(contour)
        if not (self.min_area_ratio * h * w <= area <= self.max_area_ratio * h * w):
            return None

        approx = cv2.approxPolyDP(contour, 0.02 * cv2.arcLength(contour, True), True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            quad = approx.reshape(4, 2).astype(np.float32)
        else:
            # Rounded corners often approximate to 5-8 points; accept if it fills its min-area rectangle
            rect = cv2.minAreaRect(contour)
            rect_area = rect[1][0] * rect[1][1]
            if rect_area <= 0 or area / rect_area < 0.92:
                return None
            quad = cv2.boxPoints(rect).astype(np.float32)

        sides = sorted(self._side_lengths(self._order_corners(quad)))
        short, long_ = (sides[0] + sides[1]) / 2, (sides[2] + sides[3]) / 2
        if long_ <= 0 or not (self.aspect_ratio_range[0] <= short / long_ <= self.aspect_ratio_range[1]):
            return None

        margin = self.border_margin * max(h, w)
        if (quad[:, 0].min() < margin or quad[:, 1].min() < margin
                or quad[:, 0].max() > w - 1 - margin or quad[:, 1].max() > h - 1 - margin):
            return None
        return quad

    # -- geometry -------------------------------------------------------------

    @staticmethod
    def _order_corners(pts: np.ndarray) -> np.ndarray:
        """Order 4 points as top-left, top-right, bottom-right, bottom-left."""
        pts = np.asarray(pts, dtype=np.float32).reshape(4, 2)
        s = pts.sum(axis=1)
        d = np.diff(pts, axis=1).ravel()
        return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], dtype=np.float32)

    @staticmethod
    def _side_lengths(quad: np.ndarray):
        return [float(np.linalg.norm(quad[i] - quad[(i + 1) % 4])) for i in range(4)]

    def _warp(self, image: np.ndarray, quad: np.ndarray) -> np.ndarray:
        """Perspective-correct the card into an upright (portrait) rectangle."""
        top, right, bottom, left = self._side_lengths(quad)
        width, height = int(round(max(top, bottom))), int(round(max(left, right)))
        dst = np.array([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]], dtype=np.float32)
        warped = cv2.warpPerspective(image, cv2.getPerspectiveTransform(quad, dst), (width, height))
        if warped.shape[1] > warped.shape[0]:
            warped = cv2.rotate(warped, cv2.ROTATE_90_CLOCKWISE)
        return warped

    @staticmethod
    def _tilt_angle(quad: np.ndarray) -> float:
        """Angle of the card's top edge from horizontal, in degrees (-45..45)."""
        dx, dy = quad[1] - quad[0]
        angle = float(np.degrees(np.arctan2(dy, dx)))
        return (angle + 45) % 90 - 45

    # -- scoring helpers ------------------------------------------------------

    def _calculate_confidence(self, contour, image: np.ndarray) -> float:
        """
        Calculate confidence score based on contour properties
        """
        try:
            area = cv2.contourArea(contour)
            img_area = image.shape[0] * image.shape[1]
            
            # Area-based confidence
            area_ratio = area / img_area
            area_confidence = min(1.0, area_ratio / 0.5)
            
            # Solidity (area / convex area)
            hull = cv2.convexHull(contour)
            hull_area = cv2.contourArea(hull)
            solidity = area / hull_area if hull_area > 0 else 0
            
            # Aspect ratio confidence (closer to expected ratio is better)
            x, y, w, h = cv2.boundingRect(contour)
            aspect_ratio = min(w, h) / max(w, h) if max(w, h) > 0 else 0
            aspect_score = 1.0 - min(1.0, abs(aspect_ratio - self.expected_aspect_ratio) / self.expected_aspect_ratio)

            # Combined confidence
            confidence = (area_confidence * 0.5 + solidity * 0.3 + aspect_score * 0.2)
            return min(1.0, confidence)
        except:
            return 0.5
    
    def _assess_quality(self, card_image: np.ndarray, original_gray: np.ndarray) -> float:
        """
        Assess image quality for card analysis
        """
        try:
            # Sharpness score using Laplacian variance
            laplacian_var = cv2.Laplacian(card_image, cv2.CV_64F).var()
            sharpness = min(1.0, laplacian_var / 500)
            
            # Brightness score
            if len(card_image.shape) == 3:
                brightness = np.mean(card_image) / 255.0
            else:
                brightness = np.mean(card_image) / 255.0
            
            # Ideal brightness around 0.5
            brightness_score = 1.0 - abs(0.5 - brightness)
            
            # Contrast score
            contrast = np.std(card_image)
            contrast_score = min(1.0, contrast / 100)
            
            # Combined quality
            quality = (sharpness * 0.4 + brightness_score * 0.3 + contrast_score * 0.3)
            return float(quality)
        except:
            return 0.5
    
    def _image_to_base64(self, image: np.ndarray) -> str:
        """Convert numpy image to base64 string"""
        try:
            # Convert to PIL Image
            if len(image.shape) == 3 and image.shape[2] == 3:
                pil_image = Image.fromarray(image, 'RGB')
            else:
                pil_image = Image.fromarray(image)
            
            # Save to bytes
            buffer = io.BytesIO()
            pil_image.save(buffer, format='JPEG', quality=85)
            buffer.seek(0)
            
            # Encode to base64
            b64 = base64.b64encode(buffer.getvalue()).decode()
            return b64
        except Exception as e:
            logger.error(f"Image encoding failed: {str(e)}")
            return ""
