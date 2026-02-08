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
    - Color-based detection as fallback
    """
    
    def __init__(self):
        self.min_area_ratio = 0.08  # Card must be at least 8% of image
        self.aspect_ratio_range = (0.55, 0.85)  # Tighter to match card proportions
        self.expected_aspect_ratio = 0.714  # 2.5/3.5 standard card ratio
        self.debug = True  # Enable debug logging
        
    async def detect_card(self, image_bytes: bytes) -> Dict[str, Any]:
        """
        Detect card in image and return boundaries and centered crop
        """
        try:
            # Load image
            image = Image.open(io.BytesIO(image_bytes))
            img_array = np.array(image)
            
            if self.debug:
                logger.info(f"[CardDetection] Image shape: {img_array.shape}")
            
            # Convert to grayscale for processing
            if len(img_array.shape) == 3:
                gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            else:
                gray = img_array
            
            # Try primary detection method
            result = self._detect_card_primary(gray, img_array)
            
            # If primary fails, try alternative methods
            if not result["detected"]:
                if self.debug:
                    logger.info("[CardDetection] Primary detection failed, trying alternative methods...")
                result = self._detect_card_alternative(gray, img_array)
            
            return result
            
        except Exception as e:
            logger.error(f"Card detection failed: {str(e)}")
            raise
    
    def _detect_card_primary(self, gray: np.ndarray, img_array: np.ndarray) -> Dict[str, Any]:
        """
        Primary detection using edge detection
        """
        try:
            # Edge detection
            edges = self._detect_edges(gray)
            
            # Find card contour
            card_contour, tilt_angle = self._find_card_contour(edges, img_array)
            
            if card_contour is None:
                if self.debug:
                    logger.info("[CardDetection] No contour found in primary method")
                return self._failed_detection()
            
            # Get card boundaries
            x, y, w, h = cv2.boundingRect(card_contour)
            confidence = self._calculate_confidence(card_contour, img_array)
            
            if self.debug:
                logger.info(f"[CardDetection] Primary: Found card at ({x},{y}) {w}x{h}, confidence={confidence:.2f}")
            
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
            logger.warning(f"Primary detection failed: {str(e)}")
            return self._failed_detection()
    
    def _detect_card_alternative(self, gray: np.ndarray, img_array: np.ndarray) -> Dict[str, Any]:
        """
        Alternative detection using color-based segmentation and contour analysis
        """
        try:
            # Try HSV-based detection for better robustness
            if len(img_array.shape) == 3:
                hsv = cv2.cvtColor(img_array, cv2.COLOR_RGB2HSV)
            else:
                hsv = None
            
            # Use Otsu's thresholding for better automatic threshold
            blurred = cv2.GaussianBlur(gray, (7, 7), 0)
            _, binary = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            # More aggressive morphological operations
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
            binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=3)
            binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=2)
            
            # Find contours
            contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if not contours:
                if self.debug:
                    logger.info("[CardDetection] No contours in alternative method, trying color-based...")
                return self._detect_card_by_color(img_array, gray)
            
            # Find best candidate (largest rectangular contour)
            best_contour = None
            best_score = 0
            tilt_angle = 0
            img_area = img_array.shape[0] * img_array.shape[1]
            
            for contour in contours:
                area = cv2.contourArea(contour)
                
                # More strict area filtering
                if area < img_area * 0.04:  # 4% minimum
                    continue
                
                # Approximate contour
                epsilon = 0.05 * cv2.arcLength(contour, True)  # More lenient approximation
                approx = cv2.approxPolyDP(contour, epsilon, True)
                
                # Accept 4-6 sided shapes
                if 4 <= len(approx) <= 6:
                    x, y, w, h = cv2.boundingRect(approx)
                    aspect_ratio = min(w, h) / max(w, h) if max(w, h) > 0 else 0
                    
                    # Tighter aspect ratio to reduce false positives
                    if 0.50 <= aspect_ratio <= 0.90:
                        if area > best_score:
                            best_contour = approx if len(approx) == 4 else contour
                            best_score = area
                            rect = cv2.minAreaRect(contour)
                            tilt_angle = rect[2] if rect else 0
                            
                            if self.debug:
                                logger.info(f"[CardDetection] Alternative: Found candidate, area={area:.0f}, aspect={aspect_ratio:.2f}")
            
            if best_contour is None:
                if self.debug:
                    logger.info("[CardDetection] No valid contour, trying color-based detection...")
                return self._detect_card_by_color(img_array, gray)
            
            # Get boundaries
            x, y, w, h = cv2.boundingRect(best_contour)
            confidence = self._calculate_confidence(best_contour, img_array)
            
            # Perspective correction
            corrected_img = self._apply_perspective_correction(img_array, best_contour)
            
            # Quality assessment
            quality_score = self._assess_quality(corrected_img, gray)
            
            # Encode
            crop_b64 = self._image_to_base64(corrected_img)
            
            if self.debug:
                logger.info(f"[CardDetection] Alternative: Success! confidence={confidence:.2f}, quality={quality_score:.2f}")
            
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
            logger.warning(f"Alternative detection failed: {str(e)}")
            return self._detect_card_by_color(img_array, gray)
    
    
    def _detect_card_by_color(self, img_array: np.ndarray, gray: np.ndarray) -> Dict[str, Any]:
        """
        Color-based card detection as last resort fallback
        Finds rectangular regions with distinct color
        """
        try:
            if self.debug:
                logger.info("[CardDetection] Using color-based detection...")
            
            # Use HSV for color-based detection
            if len(img_array.shape) == 3:
                hsv = cv2.cvtColor(img_array, cv2.COLOR_RGB2HSV)
            else:
                return self._failed_detection()
            
            # Get image dimensions
            height, width = img_array.shape[:2]
            center_x, center_y = width // 2, height // 2
            
            # Try to find a solid rectangular region in the center
            # Use adaptive thresholding
            blurred = cv2.GaussianBlur(gray, (15, 15), 0)
            thresh = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                          cv2.THRESH_BINARY, 31, 5)
            
            # Find contours from adaptive threshold
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if not contours:
                if self.debug:
                    logger.info("[CardDetection] No contours found in color-based detection")
                return self._failed_detection()
            
            # Find contour closest to center that looks rectangular
            best_contour = None
            best_score = 0
            
            for contour in contours:
                area = cv2.contourArea(contour)
                if area < height * width * 0.01:  # Skip tiny contours
                    continue
                
                # Approximate to polygon
                epsilon = 0.1 * cv2.arcLength(contour, True)
                approx = cv2.approxPolyDP(contour, epsilon, True)
                
                if 3 <= len(approx) <= 8:  # Accept polygons with 3-8 sides
                    x, y, w, h = cv2.boundingRect(approx)
                    aspect = min(w, h) / max(w, h) if max(w, h) > 0 else 0
                    
                    # Check if reasonably rectangular
                    if aspect >= 0.25:
                        # Score based on size and distance from center
                        center_dist = abs((x + w // 2) - center_x) + abs((y + h // 2) - center_y)
                        score = area / (center_dist + 1)  # Prefer larger, centered objects
                        
                        if score > best_score:
                            best_contour = approx
                            best_score = score
            
            if best_contour is None:
                if self.debug:
                    logger.info("[CardDetection] No rectangular region found")
                return self._failed_detection()
            
            # Get boundaries
            x, y, w, h = cv2.boundingRect(best_contour)
            confidence = max(0.5, min(1.0, best_score / 10000))  # Normalize confidence
            
            # Perspective correction if possible
            corrected_img = self._apply_perspective_correction(img_array, best_contour)
            
            # Quality assessment
            quality_score = self._assess_quality(corrected_img, gray)
            
            # Encode
            crop_b64 = self._image_to_base64(corrected_img)
            
            if self.debug:
                logger.info(f"[CardDetection] Color-based: Success! confidence={confidence:.2f}, quality={quality_score:.2f}")
            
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
                "tilt_angle": 0.0,  # No rotation data from color detection
            }
        except Exception as e:
            logger.warning(f"Color-based detection failed: {str(e)}")
            return self._failed_detection()
    
    def _failed_detection(self) -> Dict[str, Any]:
        """Return a failed detection result"""
        return {
            "detected": False,
            "confidence": 0.0,
            "boundaries": None,
            "centered_crop": None,
            "quality_score": 0.0,
            "tilt_angle": 0.0,
        }
    
    def _detect_edges(self, gray: np.ndarray) -> np.ndarray:
        """
        Detect edges using multiple methods and combine them
        """
        # Blur to reduce noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Canny edge detection with VERY lenient thresholds
        edges = cv2.Canny(blurred, 10, 80)  # Very low thresholds to catch weak edges
        
        # Dilate to connect nearby edges
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))  # Larger kernel
        edges = cv2.dilate(edges, kernel, iterations=5)  # Many iterations
        
        # Also try Sobel as alternative edge detection
        sobelx = cv2.Sobel(blurred, cv2.CV_64F, 1, 0, ksize=5)
        sobely = cv2.Sobel(blurred, cv2.CV_64F, 0, 1, ksize=5)
        sobel_edges = np.uint8(np.sqrt(sobelx**2 + sobely**2))
        sobel_edges = cv2.threshold(sobel_edges, 30, 255, cv2.THRESH_BINARY)[1]  # Lower threshold
        
        # Dilate Sobel edges
        sobel_edges = cv2.dilate(sobel_edges, kernel, iterations=3)
        
        # Combine both methods with OR
        edges = cv2.bitwise_or(edges, sobel_edges)
        
        if self.debug:
            logger.info(f"[EdgeDetection] Canny + Sobel combined, edge pixels: {np.count_nonzero(edges)}")
        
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
            box = box.astype(int)
            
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
