import type { AIAnalysisData } from "../types/card";

/**
 * Convert a raw /api/batch-analyze response into the AIAnalysisData saved on a card.
 * Missing fields become 0 or empty lists.
 */
export const extractAIAnalysisData = (
  analysisResult: any,
): AIAnalysisData | undefined => {
  try {
    const { surface_condition, centering, edge_corner, image_quality } =
      analysisResult;

    const scratches = (surface_condition?.scratch_coords || []).map(
      (s: any) => ({
        x: s.x,
        y: s.y,
        severity: s.severity,
        length: s.length,
      }),
    );

    const creases = (surface_condition?.crease_coords || []).map((c: any) => ({
      x: c.x,
      y: c.y,
      severity: c.severity,
      width: c.width,
    }));

    return {
      surfaceDefects: {
        scratches,
        creases,
        conditionScore: surface_condition?.condition_score || 0,
        damagePercentage: surface_condition?.damage_percentage || 0,
      },
      centering: {
        left: centering?.left || 0,
        right: centering?.right || 0,
        top: centering?.top || 0,
        bottom: centering?.bottom || 0,
        score: centering?.score || 0,
        h_centering: centering?.h_centering,
        v_centering: centering?.v_centering,
      },
      edgeCorner: {
        edge_score: edge_corner?.edge_score || 0,
        corner_score: edge_corner?.corner_score || 0,
      },
      imageQuality: {
        contrast: image_quality?.contrast || 0,
        brightness: image_quality?.brightness || 0,
        sharpness: image_quality?.sharpness || 0,
        noise_level: image_quality?.noise_level || 0,
        quality_score: image_quality?.quality_score || 0,
      },
    };
  } catch (e) {
    console.error("Failed to extract AI analysis data:", e);
    return undefined;
  }
};
