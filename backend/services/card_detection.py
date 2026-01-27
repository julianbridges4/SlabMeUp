"""
Card Detection Service
Uses deep learning to detect, localize, and normalize card position
"""

import cv2
import numpy as np
from PIL import Image
import io
import base64
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


class CardDetectionService:
    """
    Detects trading cards in images using:
    - Edge detection (OpenCV)
    - Contour analysis
    - Perspective normalization
    """
    
    def __init__(self):
        self.min_area_ratio = 0.15  # Card must be 15% of image
        self.aspect_ratio_range = (0.55, 0.75)  # Standard card ratio
        
    async def detect_card(self, image_bytes: bytes) -> Dict[str, Any]:
        """
        Detect card in image and return boundaries and centered crop
        """
        try:
            # Load image
            image = Image.open(io.BytesIO(image_bytes))
            img_array = np.array(image)
            
            # Convert to grayscale for processing
            if len(img_array.shape) == 3:
                gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            else:
                gray = img_array
            
            # Edge detection
            edges = self._detect_edges(gray)
            
            # Find card contour
            card_contour, tilt_angle = self._find_card_contour(edges, img_array)
            
            if card_contour is None:
                return {
                    "detected": False,
                    "confidence": 0.0,
                    "boundaries": None,
                    "centered_crop": None,
                    "quality_score": 0.0,
                    "tilt_angle": 0.0,
                }
            
            # Get card boundaries
            x, y, w, h = cv2.boundingRect(card_contour)
            confidence = self._calculate_confidence(card_contour, img_array)
            
            # Perspective correction (deskew)
            corrected_img = self._apply_perspective_correction(img_array, card_contour)
            
            # Quality assessment
            quality_score = self._assess_quality(corrected_img, gray)
            
            # Encode centered crop to base64
            crop_b64 = self._image_to_base64(corrected_img)
            
            return {
                "detected": True,
                "confidence": float(confidence),
                "boundaries": {
                    "x": int(x),
                    "y": int(y),
                    "width": int(w),
                    "height": int(h)
                },
                "centered_crop": crop_b64,
                "quality_score": float(quality_score),
                "tilt_angle": float(tilt_angle),
            }
        except Exception as e:
            logger.error(f"Card detection failed: {str(e)}")
            raise
    
    def _detect_edges(self, gray: np.ndarray) -> np.ndarray:
        """
        Detect edges using Canny edge detection
        """
        # Blur to reduce noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Canny edge detection
        edges = cv2.Canny(blurred, 50, 150)
        
        # Dilate to connect nearby edges
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        edges = cv2.dilate(edges, kernel, iterations=2)
        
        return edges
    
    def _find_card_contour(self, edges: np.ndarray, image: np.ndarray) -> tuple:
        """
        Find the main card contour from edges
        """
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return None, 0.0
        
        # Find largest contour with rectangular shape
        best_contour = None
        best_score = 0
        tilt_angle = 0
        
        img_area = image.shape[0] * image.shape[1]
        
        for contour in contours:
            area = cv2.contourArea(contour)
            
            # Filter by area
            if area < img_area * self.min_area_ratio:
                continue
            
            # Approximate contour to polygon
            epsilon = 0.02 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            
            # Check if roughly rectangular
            if len(approx) == 4:
                # Calculate aspect ratio
                x, y, w, h = cv2.boundingRect(approx)
                aspect_ratio = min(w, h) / max(w, h)
                
                if self.aspect_ratio_range[0] <= aspect_ratio <= self.aspect_ratio_range[1]:
                    # This looks like a card
                    best_contour = approx
                    best_score = area
                    
                    # Calculate tilt angle
                    rect = cv2.minAreaRect(contour)
                    tilt_angle = rect[2]
        
        return best_contour, tilt_angle
    
    def _apply_perspective_correction(self, image: np.ndarray, contour) -> np.ndarray:
        """
        Apply perspective transformation to normalize card orientation
        """
        if contour is None or len(contour) != 4:
            return image
        
        try:
            # Get corners
            rect = cv2.minAreaRect(contour)
            box = cv2.boxPoints(rect)
            box = np.int0(box)
            
            # Sort corners for perspective transform
            pts = sorted(box, key=lambda p: p[1])
            
            # Separate top and bottom
            top = sorted(pts[:2], key=lambda p: p[0])
            bottom = sorted(pts[2:], key=lambda p: p[0])
            
            src_pts = np.float32([top[0], top[1], bottom[0], bottom[1]])
            
            # Standard card size (3.5" x 2.5" ratio)
            width = int(rect[1][0])
            height = int(rect[1][1])
            
            dst_pts = np.float32([
                [0, 0],
                [width, 0],
                [0, height],
                [width, height]
            ])
            
            # Get transformation matrix
            matrix = cv2.getPerspectiveTransform(src_pts, dst_pts)
            
            # Apply perspective transformation
            warped = cv2.warpPerspective(image, matrix, (width, height))
            
            return warped
        except Exception as e:
            logger.warning(f"Perspective correction failed: {str(e)}")
            return image
    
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
            
            # Combined confidence
            confidence = (area_confidence * 0.6 + solidity * 0.4)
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
