"""
Surface Scratch Detection Service
Uses PyTorch for detecting surface damage, scratches, and creases
"""

import cv2
import numpy as np
from PIL import Image
import io
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)


class ScratchDetectionService:
    """
    Detects surface damage on trading cards using:
    - Line detection (Hough transform)
    - Texture analysis
    - Damage localization
    """
    
    def __init__(self):
        self.line_threshold = 150
        self.crease_sensitivity = 0.3
        self.min_scratch_severity = 0.55
        self.min_crease_severity = 0.60
        
    async def detect_scratches(self, image_bytes: bytes) -> Dict[str, Any]:
        """
        Detect scratches, creases, and surface damage
        """
        try:
            # Load image
            image = Image.open(io.BytesIO(image_bytes))
            img_array = np.array(image)
            
            # Convert to grayscale
            if len(img_array.shape) == 3:
                gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            else:
                gray = img_array
            
            # The card's own edge (and any background sliver from deskewing) reads as a
            # long thin line; edge wear is the edge check's job, not surface damage.
            scratches = self._away_from_rim(self._detect_line_defects(gray), gray.shape)
            creases = self._away_from_rim(self._detect_creases(gray), gray.shape)
            
            # Analyze surface condition
            condition_score, damage_percentage = self._analyze_surface_condition(
                gray, scratches, creases
            )
            
            # Generate recommendations
            recommendations = self._generate_recommendations(
                condition_score, len(scratches), len(creases)
            )
            
            return {
                "scratches_found": len(scratches) > 0,
                "scratch_coords": scratches,
                "creases_found": len(creases) > 0,
                "crease_coords": creases,
                "condition_score": float(condition_score),
                "damage_percentage": float(damage_percentage),
                "recommendations": recommendations,
            }
        except Exception as e:
            logger.error(f"Scratch detection failed: {str(e)}")
            raise
    
    RIM_FRACTION = 0.04

    def _away_from_rim(self, defects: List[Dict[str, float]], shape) -> List[Dict[str, float]]:
        h, w = shape[:2]
        mx, my = w * self.RIM_FRACTION, h * self.RIM_FRACTION
        return [d for d in defects if mx <= d["x"] <= w - mx and my <= d["y"] <= h - my]

    def _detect_line_defects(self, gray: np.ndarray) -> List[Dict[str, float]]:
        """
        Detect scratches using Hough line detection
        """
        scratches = []
        
        try:
            # Enhance edges for line detection
            edges = cv2.Canny(gray, 180, 360)
            
            # Apply Hough line detection
            lines = cv2.HoughLinesP(
                edges,
                rho=1,
                theta=np.pi/180,
                threshold=self.line_threshold,
                minLineLength=120,
                maxLineGap=4
            )
            
            if lines is None:
                return scratches
            
            # Process detected lines
            for line in lines:
                x1, y1, x2, y2 = line[0]
                
                # Calculate line properties
                length = np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
                
                # Skip very short lines (noise)
                if length < 60:
                    continue
                
                # Estimate severity based on line characteristics
                severity = self._estimate_scratch_severity(gray, x1, y1, x2, y2)
                
                if severity >= self.min_scratch_severity:
                    scratches.append({
                        "x": float((x1 + x2) / 2),
                        "y": float((y1 + y2) / 2),
                        "severity": float(severity),  # 0-1 scale
                        "length": float(length),
                    })
            
            return scratches
        except Exception as e:
            logger.warning(f"Line detection failed: {str(e)}")
            return scratches
    
    def _detect_creases(self, gray: np.ndarray) -> List[Dict[str, float]]:
        """
        Detect creases using texture analysis
        """
        creases = []
        
        try:
            # Apply morphological operations
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
            
            # Detect dark lines (creases appear dark)
            morph = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, kernel, iterations=2)
            
            # Threshold
            _, binary = cv2.threshold(morph, 130, 255, cv2.THRESH_BINARY)
            
            # Find contours
            contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in contours:
                area = cv2.contourArea(contour)
                
                # Filter by area
                if area < 700 or area > 50000:
                    continue
                
                # Get bounding rect
                x, y, w, h = cv2.boundingRect(contour)
                
                # Check if roughly linear (crease-like)
                aspect_ratio = max(w, h) / (min(w, h) + 1)
                
                if aspect_ratio > 10:  # Long and thin = crease
                    severity = self._estimate_crease_severity(gray, contour)
                    if severity >= self.min_crease_severity:
                        creases.append({
                            "x": float(x + w / 2),
                            "y": float(y + h / 2),
                            "severity": float(severity),
                            "width": float(w),
                        })
            
            return creases
        except Exception as e:
            logger.warning(f"Crease detection failed: {str(e)}")
            return creases
    
    def _estimate_scratch_severity(self, gray: np.ndarray, x1: int, y1: int, x2: int, y2: int) -> float:
        """
        Estimate scratch severity (0-1 scale)
        """
        try:
            # Sample pixels along the line
            length = int(np.sqrt((x2 - x1)**2 + (y2 - y1)**2))
            
            if length == 0:
                return 0.0
            
            # Create line mask
            mask = np.zeros_like(gray)
            cv2.line(mask, (x1, y1), (x2, y2), 255, 2)
            
            # Get contrast along the scratch
            scratch_pixels = gray[mask > 0]
            background_pixels = gray[mask == 0]
            
            if len(scratch_pixels) == 0 or len(background_pixels) == 0:
                return 0.3
            
            # Calculate contrast
            scratch_mean = np.mean(scratch_pixels)
            background_mean = np.mean(background_pixels)
            
            contrast = abs(scratch_mean - background_mean) / 255.0
            
            return min(1.0, contrast * 1.5)
        except:
            return 0.3
    
    def _estimate_crease_severity(self, gray: np.ndarray, contour) -> float:
        """
        Estimate crease severity (0-1 scale)
        """
        try:
            # Get contour area and perimeter
            area = cv2.contourArea(contour)
            perimeter = cv2.arcLength(contour, True)
            
            # Circularity (0 = line, 1 = circle)
            if perimeter == 0:
                return 0.0
            
            circularity = 4 * np.pi * area / (perimeter ** 2)
            
            # Lower circularity = more line-like = more severe crease
            severity = 1.0 - min(1.0, circularity * 4)
            
            return severity
        except:
            return 0.2
    
    def _analyze_surface_condition(self, gray: np.ndarray, scratches: List, creases: List) -> tuple:
        """
        Analyze overall surface condition
        Returns: (condition_score, damage_percentage)
        """
        try:
            # Base score
            base_score = 1.0
            
            # Normalize counts to avoid runaway penalties
            scratch_count = len(scratches)
            crease_count = len(creases)
            scratch_count_score = min(1.0, scratch_count / 30.0)
            crease_count_score = min(1.0, crease_count / 12.0)

            scratch_severity = sum(s.get("severity", 0.5) for s in scratches) / max(scratch_count, 1)
            crease_severity = sum(c.get("severity", 0.5) for c in creases) / max(crease_count, 1)

            # Weighted penalties (tuned to avoid constant 100% damage)
            scratch_penalty = (scratch_count_score * 0.20) + (scratch_severity * 0.15)
            crease_penalty = (crease_count_score * 0.25) + (crease_severity * 0.20)

            total_penalty = min(0.9, scratch_penalty + crease_penalty)

            # Calculate condition score
            condition_score = max(0.0, base_score - total_penalty)

            # Calculate damage percentage
            damage_percentage = total_penalty * 100
            
            return float(condition_score), float(min(100, damage_percentage))
        except:
            return 0.5, 50.0
    
    def _generate_recommendations(self, condition_score: float, scratch_count: int, crease_count: int) -> List[str]:
        """
        Generate recommendations based on surface condition
        """
        recommendations = []
        
        if condition_score >= 0.95:
            recommendations.append("Excellent condition - Mint grade potential")
            recommendations.append("Consider PSA 9-10 grading")
        elif condition_score >= 0.85:
            recommendations.append("Very good condition")
            recommendations.append("Consider PSA 7-8 grading")
        elif condition_score >= 0.70:
            recommendations.append("Good condition with minor wear")
            recommendations.append("Consider PSA 5-6 grading")
        else:
            recommendations.append("Significant surface damage detected")
            recommendations.append("Consider PSA 1-4 grading")
        
        if scratch_count > 5:
            recommendations.append(f"Multiple scratches detected ({scratch_count})")
        
        if crease_count > 2:
            recommendations.append(f"Significant creasing detected ({crease_count})")
        
        if not recommendations:
            recommendations.append("Card surface analysis complete")
        
        return recommendations
