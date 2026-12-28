// The /api/batch-analyze response. Mirrors backend/schemas.py field for field:
// change both together.
//
// Pixel positions (defects, centering margins) are in the deskewed card crop,
// whose size is `analysis_size`. Scores are 0-1 (1 = best); null means the check
// could not be run and was left out of the grade.

export type Grader = "opencv" | "hybrid";

export interface Size {
  width: number;
  height: number;
}

export interface Boundaries {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface ScratchCoord {
  x: number;
  y: number;
  severity: number;
  length: number;
}

export interface CreaseCoord {
  x: number;
  y: number;
  severity: number;
  width: number;
}

export type SubScore = "surface_condition" | "centering" | "edge" | "corner";

export interface CardAnalysis {
  success: true;
  analysis_size: Size;
  detection: {
    card_detected: boolean;
    confidence: number;
    boundaries: Boundaries; // in the uploaded photo
    tilt_angle: number;
  };
  centering: {
    left: number;
    right: number;
    top: number;
    bottom: number;
    h_centering: number | null;
    v_centering: number | null;
    score: number | null;
  };
  edge_corner: {
    edge_score: number | null;
    corner_score: number | null;
  };
  image_quality: {
    contrast: number;
    brightness: number;
    sharpness: number;
    noise_level: number;
    quality_score: number;
  };
  surface_condition: {
    condition_score: number;
    scratches_found: boolean;
    creases_found: boolean;
    scratch_coords: ScratchCoord[];
    crease_coords: CreaseCoord[];
    damage_percentage: number;
    recommendations: string[];
  };
  psa_grade: {
    grade: number;
    grade_label: string;
    confidence: number;
    overall_score: number;
    breakdown: Record<SubScore, number | null>;
    unassessed: SubScore[];
    reasoning: string;
    // "hybrid": Claude judged surface, edges and corners; centering is measured.
    // "opencv": the built-in checks graded everything (also when hybrid fell back).
    grader: Grader;
    check_notes: Partial<Record<SubScore, string>>; // what the vision model saw; empty for opencv
  };
  centered_crop: string; // base64 JPEG of the deskewed card
  processed_image: string;
}

export interface AnalysisFailure {
  success: false;
  error: string;
  guidance?: string | null;
}

export type AnalysisResponse = CardAnalysis | AnalysisFailure;
