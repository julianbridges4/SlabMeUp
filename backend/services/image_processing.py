"""
Image Processing Service
Preprocessing, enhancement, and normalization
"""

import cv2
import numpy as np
from PIL import Image, ImageEnhance
import io
import base64
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class ImageProcessingService:
    """
    Handles image preprocessing and enhancement
    """
    
    async def preprocess(self, image_bytes: bytes) -> Dict[str, Any]:
        """
        Preprocess image for analysis
        """
        try:
            # Load image
            image = Image.open(io.BytesIO(image_bytes))
            img_array = np.array(image)
            
            # Convert to RGB if needed
            if len(img_array.shape) == 2:
                img_array = cv2.cvtColor(img_array, cv2.COLOR_GRAY2RGB)
            elif img_array.shape[2] == 4:
                img_array = cv2.cvtColor(img_array, cv2.COLOR_RGBA2RGB)
            
            # Store original metrics
            original_contrast = self._calculate_contrast(img_array)
            original_brightness = self._calculate_brightness(img_array)
            original_sharpness = self._calculate_sharpness(img_array)
            
            # Apply preprocessing pipeline
            processed = self._apply_preprocessing(img_array)
            
            # Calculate new metrics
            new_contrast = self._calculate_contrast(processed)
            new_brightness = self._calculate_brightness(processed)
            new_sharpness = self._calculate_sharpness(processed)
            
            # Calculate noise level
            noise_level = self._estimate_noise_level(processed)
            
            # Encode to base64
            processed_b64 = self._image_to_base64(processed)
            
            return {
                "processed": processed_b64,
                "contrast": float(new_contrast),
                "brightness": float(new_brightness),
                "sharpness": float(new_sharpness),
                "noise_level": float(noise_level),
                "improvements": {
                    "contrast_improved": new_contrast > original_contrast,
                    "brightness_normalized": 0.4 < new_brightness < 0.6,
                    "sharpness_enhanced": new_sharpness > original_sharpness,
                }
            }
        except Exception as e:
            logger.error(f"Image preprocessing failed: {str(e)}")
            raise

    async def analyze_edges_corners(self, image_bytes: bytes) -> Dict[str, Any]:
        """
        Analyze edge and corner sharpness to approximate edge/corner condition.
        Returns normalized scores in range 0-1.
        """
        try:
            image = Image.open(io.BytesIO(image_bytes))
            img_array = np.array(image)
            if len(img_array.shape) == 3:
                gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            else:
                gray = img_array

            h, w = gray.shape[:2]
            band = max(4, int(min(h, w) * 0.08))
            corner = max(6, int(min(h, w) * 0.12))

            def sharpness_score(region: np.ndarray) -> float:
                if region.size == 0:
                    return 0.0
                var = cv2.Laplacian(region, cv2.CV_64F).var()
                return float(min(1.0, var / 180.0))

            def edge_clean_score(region: np.ndarray) -> float:
                if region.size == 0:
                    return 0.0
                edges = cv2.Canny(region, 120, 240)
                density = float(np.count_nonzero(edges)) / float(region.size)
                return float(max(0.0, 1.0 - density * 0.15))

            top = gray[:band, :]
            bottom = gray[-band:, :]
            left = gray[:, :band]
            right = gray[:, -band:]
            edge_scores = [
                0.90 * sharpness_score(top) + 0.10 * edge_clean_score(top),
                0.90 * sharpness_score(bottom) + 0.10 * edge_clean_score(bottom),
                0.90 * sharpness_score(left) + 0.10 * edge_clean_score(left),
                0.90 * sharpness_score(right) + 0.10 * edge_clean_score(right),
            ]

            tl = gray[:corner, :corner]
            tr = gray[:corner, -corner:]
            bl = gray[-corner:, :corner]
            br = gray[-corner:, -corner:]
            corner_scores = [
                0.90 * sharpness_score(tl) + 0.10 * edge_clean_score(tl),
                0.90 * sharpness_score(tr) + 0.10 * edge_clean_score(tr),
                0.90 * sharpness_score(bl) + 0.10 * edge_clean_score(bl),
                0.90 * sharpness_score(br) + 0.10 * edge_clean_score(br),
            ]

            edge_score = float(np.mean(edge_scores))
            corner_score = float(np.mean(corner_scores))

            # Make edge/corner scores more forgiving (compress into higher range)
            edge_score = 0.65 + 0.35 * edge_score
            corner_score = 0.65 + 0.35 * corner_score

            return {
                "edge_score": edge_score,
                "corner_score": corner_score,
            }
        except Exception as e:
            logger.error(f"Edge/corner analysis failed: {str(e)}")
            return {
                "edge_score": 0.5,
                "corner_score": 0.5,
            }
    
    def _apply_preprocessing(self, image: np.ndarray) -> np.ndarray:
        """
        Apply full preprocessing pipeline
        """
        # 1. Noise reduction
        denoised = cv2.fastNlMeansDenoisingColored(
            image,
            None,
            h=10,
            hColor=10,
            templateWindowSize=7,
            searchWindowSize=21,
        )
        
        # 2. Contrast enhancement using CLAHE
        lab = cv2.cvtColor(denoised, cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        l = clahe.apply(l)
        
        enhanced = cv2.merge([l, a, b])
        enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2RGB)
        
        # 3. Normalize brightness
        normalized = self._normalize_brightness(enhanced)
        
        # 4. Sharpening
        sharpened = self._apply_sharpening(normalized)
        
        return sharpened
    
    def _normalize_brightness(self, image: np.ndarray) -> np.ndarray:
        """
        Normalize image brightness
        """
        # Convert to LAB
        lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        
        # Normalize L channel
        l = cv2.equalizeHist(l)
        
        # Merge back
        enhanced = cv2.merge([l, a, b])
        result = cv2.cvtColor(enhanced, cv2.COLOR_LAB2RGB)
        
        return result
    
    def _apply_sharpening(self, image: np.ndarray) -> np.ndarray:
        """
        Sharpen image using unsharp masking
        """
        # Create blurred version
        blurred = cv2.GaussianBlur(image, (0, 0), 2)
        
        # Unsharp mask
        sharpened = cv2.addWeighted(image, 1.5, blurred, -0.5, 0)
        
        # Clip values
        sharpened = np.clip(sharpened, 0, 255).astype(np.uint8)
        
        return sharpened
    
    def _calculate_contrast(self, image: np.ndarray) -> float:
        """
        Calculate image contrast (0-1 scale)
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        else:
            gray = image
        
        # Contrast is standard deviation / max possible
        std = np.std(gray)
        contrast = std / 127.5  # Max std is 127.5
        
        return min(1.0, contrast)
    
    def _calculate_brightness(self, image: np.ndarray) -> float:
        """
        Calculate image brightness (0-1 scale)
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        else:
            gray = image
        
        brightness = np.mean(gray) / 255.0
        return brightness
    
    def _calculate_sharpness(self, image: np.ndarray) -> float:
        """
        Calculate image sharpness using Laplacian variance
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        else:
            gray = image
        
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        sharpness = min(1.0, laplacian_var / 500)
        
        return sharpness
    
    def _estimate_noise_level(self, image: np.ndarray) -> float:
        """
        Estimate noise level in image (0-1 scale)
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        else:
            gray = image
        
        # Apply Laplacian filter
        laplacian = cv2.Laplacian(gray, cv2.CV_64F)
        
        # High-frequency content (noise)
        noise_estimate = np.std(laplacian)
        
        # Normalize
        noise_level = min(1.0, noise_estimate / 100)
        
        return noise_level
    
    def _image_to_base64(self, image: np.ndarray) -> str:
        """Convert numpy image to base64 string"""
        try:
            # Convert to PIL Image
            if len(image.shape) == 3:
                pil_image = Image.fromarray(image, 'RGB')
            else:
                pil_image = Image.fromarray(image)
            
            # Save to bytes
            buffer = io.BytesIO()
            pil_image.save(buffer, format='JPEG', quality=90)
            buffer.seek(0)
            
            # Encode to base64
            b64 = base64.b64encode(buffer.getvalue()).decode()
            return b64
        except Exception as e:
            logger.error(f"Image encoding failed: {str(e)}")
            return ""
