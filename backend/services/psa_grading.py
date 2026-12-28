"""
PSA Grading Service
Converts surface analysis metrics into PSA 1-10 grading scale
"""

import logging
from typing import Any, Dict, List, Optional
import numpy as np

logger = logging.getLogger(__name__)


class PSAGradingService:
    """
    Converts image quality and surface condition metrics into PSA 1-10 grading scale.
    
    PSA grading scale (labels as PSA prints them):
    1 PR, 2 GOOD, 3 VG, 4 VG-EX, 5 EX, 6 EX-MT, 7 NM, 8 NM-MT, 9 MINT, 10 GEM-MT

    Sub-scores of None mean "not measured" and are left out of the grade
    (and reported in `unassessed`) instead of being replaced with a guess.
    """
    
    def __init__(self):
        # Using grade-down principle; weights are not used in overall score
        self.weights = {}
    
    def calculate_grade(self, analysis: Dict[str, Any], vision: Optional[Any] = None) -> Dict[str, Any]:
        """
        Calculate PSA grade (1-10) from comprehensive analysis data.
        
        Args:
            analysis: Dict containing:
                - surface_condition: {condition_score: 0-1, damage_percentage: 0-100, scratches_found: bool, creases_found: bool}
                - image_quality: {contrast: 0-1, sharpness: 0-1, brightness: 0-1, noise_level: 0-1, quality_score: 0-1}
                - detection: {tilt_angle: degrees, confidence: 0-1}
            vision: a VisionResult from the hybrid grader, or None for OpenCV only.
                When it succeeded, its surface/edge/corner scores replace the OpenCV
                ones (centering is always the OpenCV measurement). When it failed,
                the OpenCV scores are used and the reasoning says why.
        
        Returns:
            Dict with:
                - grade: 1-10 PSA grade
                - grade_label: Human readable grade name
                - confidence: 0-1 confidence in the grade
                - breakdown: Individual component scores
                - reasoning: Explanation of grade
        """
        try:
            # Extract metrics
            surface_data = analysis.get("surface_condition", {})
            image_data = analysis.get("image_quality", {})
            detection_data = analysis.get("detection", {})
            
            # Calculate individual component scores (0-1)
            surface_score = self._score_surface_condition(surface_data)
            centering_data = analysis.get("centering", {})
            edge_corner_data = analysis.get("edge_corner", {})
            centering_score = centering_data.get("score")
            edge_score = edge_corner_data.get("edge_score")
            corner_score = edge_corner_data.get("corner_score")

            sub_scores = {
                "surface_condition": surface_score,
                "centering": centering_score,
                "edge": edge_score,
                "corner": corner_score,
            }
            grader = "opencv"
            check_notes: Dict[str, str] = {}
            if vision is not None and vision.ok:
                grader = "hybrid"
                sub_scores.update(vision.scores)
                check_notes = dict(vision.notes)
            measured = {k: float(v) for k, v in sub_scores.items() if v is not None}
            unassessed = [k for k, v in sub_scores.items() if v is None]

            # Grade-down principle: overall score is capped by weakest measured attribute
            overall_score = min(measured.values())
            
            # Convert to PSA grade (1-10)
            grade = self._score_to_grade(overall_score)
            grade_label = self._get_grade_label(grade)
            
            # Calculate confidence based on various factors
            confidence = self._calculate_confidence(
                list(measured.values()), detection_data, overall_score
            )
            # Each unmeasured attribute could have pulled the grade down
            confidence *= 0.85 ** len(unassessed)
            
            # Generate reasoning
            if grader == "hybrid":
                lowest = [k for k, v in measured.items() if v == overall_score]
                reasoning = " | ".join([vision.summary] + [check_notes[k] for k in lowest if check_notes.get(k)])
            else:
                reasoning = self._generate_reasoning(
                    grade, surface_data, image_data, detection_data
                )
                if vision is not None:
                    reasoning += f" | Vision grading unavailable ({vision.error}); used the built-in checks"
            if unassessed:
                names = ", ".join(k.replace("_condition", "") for k in unassessed)
                reasoning += f" | Could not assess: {names} - grade is based on the rest"
            
            return {
                "grade": grade,
                "grade_label": grade_label,
                "confidence": float(confidence),
                "overall_score": float(overall_score),
                "breakdown": {k: (float(v) if v is not None else None) for k, v in sub_scores.items()},
                "unassessed": unassessed,
                "reasoning": reasoning,
                "grader": grader,
                "check_notes": check_notes,
            }
        except Exception as e:
            logger.error(f"PSA grading failed: {str(e)}")
            raise
    
    def _score_surface_condition(self, surface_data: Dict[str, Any]) -> float:
        """
        Score surface condition (0-1) based on damage metrics.
        This is the primary factor in PSA grading.
        """
        condition_score = surface_data.get("condition_score", 0.5)
        damage_percentage = surface_data.get("damage_percentage", 50)
        scratches_found = surface_data.get("scratches_found", False)
        creases_found = surface_data.get("creases_found", False)
        
        # Start with base condition score
        score = condition_score
        
        # Penalize for damage
        damage_penalty = (damage_percentage / 100.0) * 0.5
        score = max(0, score - damage_penalty)
        
        # Additional penalties for specific issues
        if creases_found:
            score *= 0.85  # Creases heavily impact grade
        
        if scratches_found:
            score *= 0.90  # Scratches also impact grade
        
        return np.clip(score, 0, 1)
    
    def _score_tilt_angle(self, tilt_angle: float) -> float:
        """
        Score based on card tilt angle.
        Straight cards look more professional and score higher.
        """
        # Convert to absolute angle (0-90 degrees)
        abs_angle = abs(tilt_angle)
        
        if abs_angle <= 2:  # Nearly perfect
            return 1.0
        elif abs_angle <= 5:  # Very good
            return 0.95
        elif abs_angle <= 10:  # Good
            return 0.85
        elif abs_angle <= 20:  # Acceptable
            return 0.70
        else:  # Needs straightening
            return 0.50
    
    def _score_to_grade(self, overall_score: float) -> int:
        """
        Convert 0-1 overall score to PSA 1-10 grade.
        """
        # Map 0-1 score to 1-10 grade
        grade = 1 + (overall_score * 9)
        
        # Round to nearest integer
        grade = max(1, min(10, round(grade)))
        
        return int(grade)
    
    def _get_grade_label(self, grade: int) -> str:
        """Get human-readable label for PSA grade."""
        labels = {
            1: "PR",
            2: "GOOD",
            3: "VG",
            4: "VG-EX",
            5: "EX",
            6: "EX-MT",
            7: "NM",
            8: "NM-MT",
            9: "MINT",
            10: "GEM-MT",
        }
        return labels.get(grade, "Unknown")
    
    def _calculate_confidence(
        self,
        scores: List[float],
        detection_data: Dict[str, Any],
        overall_score: float
    ) -> float:
        """
        Calculate confidence in the grade (0-1).
        Higher when metrics are consistent and reliable.
        """
        confidence = 0.7  # Base confidence
        
        # Boost confidence if card was detected confidently
        detection_confidence = detection_data.get("confidence", 0.5)
        confidence += detection_confidence * 0.2

        # Penalize large spread between sub-scores
        spread = max(scores) - min(scores)
        confidence *= max(0.7, 1.0 - spread * 0.5)
        
        # Reduce confidence for extreme grades (very high or very low)
        # as edge cases are harder to assess
        if overall_score < 0.2 or overall_score > 0.95:
            confidence *= 0.85
        
        return np.clip(confidence, 0, 1)
    
    def _generate_reasoning(
        self,
        grade: int,
        surface_data: Dict[str, Any],
        image_data: Dict[str, Any],
        detection_data: Dict[str, Any]
    ) -> str:
        """
        Generate human-readable explanation for the grade.
        """
        reasons = []
        
        # Surface condition feedback
        condition_score = surface_data.get("condition_score", 0.5)
        damage_percentage = surface_data.get("damage_percentage", 0)
        scratches = surface_data.get("scratches_found", False)
        creases = surface_data.get("creases_found", False)
        
        if condition_score > 0.8:
            reasons.append("Excellent surface condition with minimal wear")
        elif condition_score > 0.6:
            reasons.append("Good surface condition with some minor wear")
        elif condition_score > 0.4:
            reasons.append("Moderate surface condition with visible wear")
        else:
            reasons.append("Poor surface condition with extensive wear")
        
        if damage_percentage > 20:
            reasons.append(f"Significant damage detected ({damage_percentage:.0f}% of surface)")
        elif damage_percentage > 5:
            reasons.append(f"Minor damage detected ({damage_percentage:.0f}% of surface)")
        
        if creases:
            reasons.append("Creases detected - significantly impacts grade")
        
        if scratches:
            reasons.append("Scratches detected - affects surface grade")
        
        # Remove image/tilt feedback from grade-down evaluation
        
        # Grade-specific guidance
        if grade >= 9:
            reasons.append("This card is in exceptional condition - highly desirable")
        elif grade >= 7:
            reasons.append("This card is in near-mint condition - very collectable")
        elif grade >= 5:
            reasons.append("This card is in excellent condition - good collectible")
        elif grade >= 3:
            reasons.append("This card has visible wear - entry-level collectible")
        else:
            reasons.append("This card has significant damage - lower collectible value")
        
        return " | ".join(reasons)
    
    def calculate_grade_distribution(
        self, grades: List[int]
    ) -> Dict[str, Any]:
        """
        Calculate statistics about a collection of grades.
        """
        if not grades:
            return {
                "total_cards": 0,
                "average_grade": 0,
                "median_grade": 0,
                "distribution": {}
            }
        
        grades_array = np.array(grades)
        
        # Calculate distribution
        distribution = {}
        for grade in range(1, 11):
            count = np.sum(grades_array == grade)
            distribution[str(grade)] = int(count)
        
        return {
            "total_cards": len(grades),
            "average_grade": float(np.mean(grades_array)),
            "median_grade": float(np.median(grades_array)),
            "min_grade": int(np.min(grades_array)),
            "max_grade": int(np.max(grades_array)),
            "std_dev": float(np.std(grades_array)),
            "distribution": distribution,
        }
