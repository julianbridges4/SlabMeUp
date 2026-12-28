// The parts of the /api/batch-analyze response that the scan screen reads.
// TODO(phase 1): replace with one contract shared with the backend's response models.

export interface CardAnalysis {
  detection: {
    confidence: number;
    boundaries: { x: number; y: number; width: number; height: number };
    tilt_angle: number;
  };
  image_quality: {
    quality_score: number;
    contrast: number;
    brightness: number;
    sharpness: number;
    noise_level?: number;
  };
  surface_condition: {
    condition_score: number;
    damage_percentage: number;
    scratches_found: boolean;
    creases_found: boolean;
    recommendations: string[];
  };
  centering?: {
    left: number;
    right: number;
    top: number;
    bottom: number;
    score: number;
  };
  edge_corner?: {
    edge_score: number;
    corner_score: number;
  };
  psa_grade: {
    grade: number;
    grade_label: string;
    confidence: number;
    overall_score: number;
    reasoning: string;
    breakdown?: {
      surface_condition?: number;
      centering?: number;
      edge?: number;
      corner?: number;
    };
  };
}
