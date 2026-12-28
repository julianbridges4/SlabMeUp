// Card as stored on the device, including the AI analysis saved with it.

export interface DefectCoord {
  x: number;
  y: number;
  severity: number;  // 0-1 scale
  length?: number;   // For scratches
  width?: number;    // For creases
}

export interface CenteringData {
  left: number;
  right: number;
  top: number;
  bottom: number;
  score: number;  // 0-1 scale (overall)
  h_centering?: number;  // 0-1 scale (horizontal balance)
  v_centering?: number;  // 0-1 scale (vertical balance)
}

export interface EdgeCornerData {
  edge_score: number;  // 0-1 scale
  corner_score: number;  // 0-1 scale
}

export interface AIAnalysisData {
  surfaceDefects: {
    scratches: DefectCoord[];
    creases: DefectCoord[];
    conditionScore: number;  // 0-1 scale
    damagePercentage: number;  // 0-100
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
  photoUri?: string;
  scannedDate: string;
  aiAnalysis?: AIAnalysisData;  // Optional AI analysis data
}
