import type { CardAnalysis } from "../types/analysis";
import type { AIAnalysisData } from "../types/card";

/**
 * Convert a /api/batch-analyze response into the AIAnalysisData saved on a card.
 * Pixel positions become fractions of the card crop so they can be drawn at any size.
 */
export const extractAIAnalysisData = (
  analysis: CardAnalysis,
): AIAnalysisData => {
  const { width, height } = analysis.analysis_size;
  const { surface_condition, centering, edge_corner, image_quality, psa_grade } =
    analysis;

  return {
    coordinates: "crop-fraction",
    cropAspectRatio: width / height,
    aiGrade: psa_grade.grade,
    unassessed: psa_grade.unassessed,
    grader: psa_grade.grader,
    checkNotes: psa_grade.check_notes,
    surfaceDefects: {
      scratches: surface_condition.scratch_coords.map((s) => ({
        x: s.x / width,
        y: s.y / height,
        severity: s.severity,
        length: s.length / width,
      })),
      creases: surface_condition.crease_coords.map((c) => ({
        x: c.x / width,
        y: c.y / height,
        severity: c.severity,
        width: c.width / width,
      })),
      conditionScore: surface_condition.condition_score,
      damagePercentage: surface_condition.damage_percentage,
    },
    centering: {
      left: centering.left / width,
      right: centering.right / width,
      top: centering.top / height,
      bottom: centering.bottom / height,
      score: centering.score,
      h_centering: centering.h_centering,
      v_centering: centering.v_centering,
    },
    edgeCorner: {
      edge_score: edge_corner.edge_score,
      corner_score: edge_corner.corner_score,
    },
    imageQuality: { ...image_quality },
  };
};
