// Card as stored on the device, including the AI analysis saved with it.

import type { Grader, SubScore } from "./analysis";

// Positions are fractions (0-1) of the card crop's width/height, so they can be
// drawn over the crop at any display size.
export interface DefectCoord {
  x: number;
  y: number;
  severity: number; // 0-1
  length?: number; // scratches: fraction of crop width
  width?: number; // creases: fraction of crop width
}

export interface CenteringData {
  // Border widths as fractions of the crop's width (left/right) or height (top/bottom)
  left: number;
  right: number;
  top: number;
  bottom: number;
  score: number | null; // null = not measured (e.g. full-bleed card)
  h_centering?: number | null; // 0-1 horizontal balance
  v_centering?: number | null; // 0-1 vertical balance
}

export interface EdgeCornerData {
  edge_score: number | null;
  corner_score: number | null;
}

export interface AIAnalysisData {
  // "crop-fraction": positions are 0-1 of the crop (current format). Analyses saved
  // before this field existed used photo pixels and have no defect positions.
  coordinates?: "crop-fraction";
  cropAspectRatio?: number; // crop width / height
  aiGrade?: number; // what the AI suggested, before any user change
  unassessed?: SubScore[];
  grader?: Grader; // missing on analyses saved before hybrid grading existed
  checkNotes?: Partial<Record<SubScore, string>>;
  surfaceDefects: {
    scratches: DefectCoord[];
    creases: DefectCoord[];
    conditionScore: number; // 0-1
    damagePercentage: number; // 0-100
  };
  centering: CenteringData;
  edgeCorner: EdgeCornerData;
  imageQuality: {
    contrast: number;
    brightness: number;
    sharpness: number;
    noise_level: number;
    quality_score: number;
  };
}

export interface Card {
  id?: string;
  grade: number;
  cardName?: string;
  year?: string;
  photoUri?: string; // the full photo
  cropUri?: string; // the deskewed card the analysis positions refer to
  scannedDate: string;
  aiAnalysis?: AIAnalysisData;
}
