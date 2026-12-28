// PSA grade labels as PSA prints them. Keep in step with backend/services/psa_grading.py.
export const PSA_LABELS: Record<number, string> = {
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
};

export const getGradeLabel = (grade: number): string =>
  PSA_LABELS[grade] ?? "Unknown";

export const getGradeColor = (grade: number): string => {
  if (grade <= 2) return "#ff6b6b";
  if (grade <= 4) return "#ffa94d";
  if (grade <= 6) return "#ffd43b";
  if (grade <= 8) return "#a9e34b";
  return "#51cf66";
};
