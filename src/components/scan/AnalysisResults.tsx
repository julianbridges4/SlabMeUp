import React from "react";
import { StyleSheet, Text, View } from "react-native";
import type { CardAnalysis } from "../../types/analysis";

interface AnalysisResultsProps {
  analysis: CardAnalysis | null;
}

/** The AI grade, category scores and image/surface details shown after a scan. */
export function AnalysisResults({ analysis }: AnalysisResultsProps) {
  if (!analysis) return null;

  const { detection, image_quality, surface_condition, psa_grade } = analysis;
  const formatPercent = (value?: number, digits: number = 0) =>
    typeof value === "number" ? `${(value * 100).toFixed(digits)}%` : "—";
  const formatNumber = (
    value?: number,
    digits: number = 1,
    suffix: string = "",
  ) =>
    typeof value === "number" ? `${value.toFixed(digits)}${suffix}` : "—";
  const safeRecommendations = Array.isArray(
    surface_condition?.recommendations,
  )
    ? surface_condition.recommendations
    : [];
  const scoreToTen = (value?: number) => {
    if (typeof value !== "number") return "—";
    const clamped = Math.max(0, Math.min(1, value));
    const raw = 1 + clamped * 9; // 1-10 scale
    const rounded = Math.round(raw * 2) / 2; // .5 increments
    return rounded.toFixed(1);
  };
  const breakdown = psa_grade?.breakdown || {};
  const getScore = (value?: number, fallback?: number) =>
    typeof value === "number"
      ? value
      : typeof fallback === "number"
        ? fallback
        : undefined;

  return (
    <View style={styles.analysisContainer}>
      <Text style={styles.analysisTitle}>🤖 AI Analysis Results</Text>

      {/* AI Grade Recommendation */}
      {psa_grade && (
        <View
          style={[
            styles.resultSection,
            { backgroundColor: "#1a1a1a", paddingHorizontal: 12 },
          ]}
        >
          <Text style={styles.aiGradeLabel}>AI-Generated Grade</Text>
          <View style={styles.gradeDisplayContainer}>
            <Text style={styles.aiGradeValue}>{psa_grade.grade}</Text>
            <View style={styles.gradeLabelContainer}>
              <Text style={styles.aiGradeText}>{psa_grade.grade_label}</Text>
              <Text style={styles.confidenceText}>
                {formatPercent(psa_grade.confidence, 0)} Confidence
              </Text>
            </View>
          </View>
          <Text style={styles.reasoningText}>
            {psa_grade.reasoning || ""}
          </Text>
          <Text style={styles.adjustText}>
            💡 You can adjust the grade below if you disagree
          </Text>
        </View>
      )}

      {/* Detection Results */}
      <View style={styles.resultSection}>
        <Text style={styles.resultLabel}>Card Detection</Text>
        <Text style={styles.resultValue}>
          Confidence: {formatPercent(detection?.confidence, 0)}
        </Text>
        <Text style={styles.resultValue}>
          Tilt: {formatNumber(detection?.tilt_angle, 1, "°")}
        </Text>
      </View>

      {/* Category Ratings */}
      <View style={styles.resultSection}>
        <Text style={styles.resultLabel}>Grading Categories (1–10)</Text>
        <Text style={styles.resultSmall}>
          Surface:{" "}
          {scoreToTen(
            getScore(
              surface_condition?.condition_score,
              breakdown.surface_condition,
            ),
          )}
        </Text>
        <Text style={styles.resultSmall}>
          Centering:{" "}
          {scoreToTen(
            getScore(
              analysis.centering?.score,
              breakdown.centering,
            ),
          )}
        </Text>
        <Text style={styles.resultSmall}>
          Corners:{" "}
          {scoreToTen(
            getScore(
              analysis.edge_corner?.corner_score,
              breakdown.corner,
            ),
          )}
        </Text>
        <Text style={styles.resultSmall}>
          Edges:{" "}
          {scoreToTen(
            getScore(
              analysis.edge_corner?.edge_score,
              breakdown.edge,
            ),
          )}
        </Text>
      </View>

      {/* Image Quality */}
      <View style={styles.resultSection}>
        <Text style={styles.resultLabel}>Image Quality</Text>
        <Text style={styles.resultValue}>
          Overall: {formatPercent(image_quality?.quality_score, 0)}
        </Text>
        <Text style={styles.resultSmall}>
          Sharpness: {formatPercent(image_quality?.sharpness, 0)}
        </Text>
        <Text style={styles.resultSmall}>
          Contrast: {formatPercent(image_quality?.contrast, 0)}
        </Text>
      </View>

      {/* Surface Condition */}
      <View style={styles.resultSection}>
        <Text style={styles.resultLabel}>Surface Condition</Text>
        <Text style={styles.resultValue}>
          Score:{" "}
          {formatPercent(surface_condition?.condition_score, 0).replace(
            "%",
            "",
          )}
          /100
        </Text>
        <Text style={styles.resultSmall}>
          Damage: {formatNumber(surface_condition?.damage_percentage, 1, "%")}
        </Text>
        {surface_condition?.scratches_found && (
          <Text style={[styles.resultSmall, { color: "#ff6b6b" }]}>
            ⚠ Scratches detected
          </Text>
        )}
        {surface_condition?.creases_found && (
          <Text style={[styles.resultSmall, { color: "#ff6b6b" }]}>
            ⚠ Creases detected
          </Text>
        )}
      </View>

      {/* Recommendations */}
      {safeRecommendations.length > 0 && (
        <View style={styles.resultSection}>
          <Text style={styles.resultLabel}>Recommendations</Text>
          {safeRecommendations.map((rec, idx) => (
            <Text key={idx} style={styles.resultSmall}>
              • {rec}
            </Text>
          ))}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  analysisContainer: {
    backgroundColor: "#0a0a0a",
    borderRadius: 12,
    padding: 12,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: "#333",
  },
  analysisTitle: {
    color: "#51cf66",
    fontSize: 16,
    fontWeight: "bold",
    marginBottom: 10,
  },
  aiGradeLabel: {
    color: "#51cf66",
    fontSize: 12,
    fontWeight: "bold",
    marginBottom: 6,
    textTransform: "uppercase",
  },
  gradeDisplayContainer: {
    flexDirection: "row",
    alignItems: "center",
    marginBottom: 10,
    paddingHorizontal: 10,
    paddingVertical: 8,
    backgroundColor: "#0a0a0a",
    borderRadius: 8,
    borderWidth: 2,
    borderColor: "#51cf66",
  },
  aiGradeValue: {
    fontSize: 36,
    fontWeight: "bold",
    color: "#51cf66",
    marginRight: 12,
    minWidth: 50,
    textAlign: "center",
  },
  gradeLabelContainer: {
    flex: 1,
  },
  aiGradeText: {
    color: "#fff",
    fontSize: 14,
    fontWeight: "bold",
    marginBottom: 3,
  },
  confidenceText: {
    color: "#999",
    fontSize: 11,
  },
  reasoningText: {
    color: "#bbb",
    fontSize: 12,
    lineHeight: 16,
    fontStyle: "italic",
    paddingHorizontal: 3,
    marginBottom: 6,
  },
  adjustText: {
    color: "#51cf66",
    fontSize: 11,
    marginTop: 6,
    fontWeight: "600",
  },
  resultSection: {
    marginBottom: 10,
    paddingBottom: 10,
    borderBottomWidth: 1,
    borderBottomColor: "#333",
  },
  resultLabel: {
    color: "#999",
    fontSize: 11,
    fontWeight: "600",
    marginBottom: 3,
    textTransform: "uppercase",
  },
  resultValue: {
    color: "#51cf66",
    fontSize: 13,
    fontWeight: "bold",
    marginBottom: 1,
  },
  resultSmall: {
    color: "#bbb",
    fontSize: 11,
    marginBottom: 1,
    marginLeft: 6,
  },
});
