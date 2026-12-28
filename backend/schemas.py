"""
Response models for the analysis API.

These are the contract with the app: src/types/analysis.ts mirrors them field for field.
Change both together.

Pixel positions (defects, centering margins) are in the coordinate space of the
deskewed card crop, whose size is given by `analysis_size`.
Scores are 0-1, where 1 is best. A score of None means the check could not be run;
it is left out of the grade rather than guessed.
"""

from typing import Dict, List, Optional

from pydantic import BaseModel


class Size(BaseModel):
    width: int
    height: int


class Boundaries(BaseModel):
    x: int
    y: int
    width: int
    height: int


class Detection(BaseModel):
    card_detected: bool
    confidence: float
    boundaries: Boundaries  # in the uploaded (EXIF-rotated) photo
    tilt_angle: float


class Centering(BaseModel):
    left: float
    right: float
    top: float
    bottom: float
    h_centering: Optional[float] = None
    v_centering: Optional[float] = None
    score: Optional[float] = None


class EdgeCorner(BaseModel):
    edge_score: Optional[float] = None
    corner_score: Optional[float] = None


class ImageQuality(BaseModel):
    contrast: float
    brightness: float
    sharpness: float
    noise_level: float
    quality_score: float


class ScratchCoord(BaseModel):
    x: float
    y: float
    severity: float
    length: float


class CreaseCoord(BaseModel):
    x: float
    y: float
    severity: float
    width: float


class SurfaceCondition(BaseModel):
    condition_score: float
    scratches_found: bool
    creases_found: bool
    scratch_coords: List[ScratchCoord]
    crease_coords: List[CreaseCoord]
    damage_percentage: float
    recommendations: List[str]


class GradeBreakdown(BaseModel):
    surface_condition: Optional[float] = None
    centering: Optional[float] = None
    edge: Optional[float] = None
    corner: Optional[float] = None


class PSAGrade(BaseModel):
    grade: int
    grade_label: str
    confidence: float
    overall_score: float
    breakdown: GradeBreakdown
    unassessed: List[str]  # sub-scores that could not be measured
    reasoning: str
    grader: str = "opencv"  # "opencv", or "hybrid" (Claude judged surface, edges, corners)
    check_notes: Dict[str, str] = {}  # breakdown key -> what the vision model saw; empty for opencv


class BatchAnalyzeResponse(BaseModel):
    success: bool = True
    analysis_size: Size
    detection: Detection
    centering: Centering
    edge_corner: EdgeCorner
    image_quality: ImageQuality
    surface_condition: SurfaceCondition
    psa_grade: PSAGrade
    centered_crop: str  # base64 JPEG of the deskewed card
    processed_image: str  # base64 JPEG after enhancement


class AnalysisFailure(BaseModel):
    success: bool = False
    error: str
    guidance: Optional[str] = None
