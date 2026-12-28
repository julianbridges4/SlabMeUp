import { CameraView, useCameraPermissions } from "expo-camera";
import React, { useContext, useEffect, useRef, useState } from "react";
import {
    ActivityIndicator,
    Pressable,
    ScrollView,
    StyleSheet,
    Text,
    TouchableOpacity,
    View,
    useWindowDimensions,
} from "react-native";
import { GradeSelector } from "../src/components/GradeSelector";
import { CardContext } from "../src/context/CardContext";
import { mlBackendService } from "../src/utils/mlBackendService";

interface CardAnalysis {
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
  };
  surface_condition: {
    condition_score: number;
    damage_percentage: number;
    scratches_found: boolean;
    creases_found: boolean;
    recommendations: string[];
  };
  psa_grade: {
    grade: number;
    grade_label: string;
    confidence: number;
    overall_score: number;
    reasoning: string;
  };
}

export default function ScanScreen() {
  const [permission, requestPermission] = useCameraPermissions();
  const [grade, setGrade] = useState<number | null>(null);
  const [cardName, setCardName] = useState("");
  const [year, setYear] = useState("");
  const cameraRef = useRef<CameraView>(null);
  const { addCard } = useContext(CardContext);
  const [hasPhoto, setHasPhoto] = useState(false);
  const [photoUri, setPhotoUri] = useState<string | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState<CardAnalysis | null>(null);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const { width: windowWidth } = useWindowDimensions();

  // Create responsive styles based on window dimensions
  const getResponsiveStyles = () => {
    const cardFrameWidth = Math.min(windowWidth * 0.85, 350);
    const cardFrameHeight = cardFrameWidth * 1.4; // Maintain 280:400 aspect ratio
    const baseFontSize = windowWidth / 30;
    const isSmallScreen = windowWidth < 375;

    return {
      cardFrameWidth,
      cardFrameHeight,
      baseFontSize: Math.max(12, baseFontSize),
      smallFontSize: Math.max(10, windowWidth / 40),
      largeFontSize: Math.max(18, windowWidth / 20),
      headingFontSize: Math.max(20, windowWidth / 18),
      padding: isSmallScreen ? 12 : 16,
      largeGradeFontSize: cardFrameWidth > 300 ? 48 : 36,
    };
  };

  useEffect(() => {
    mlBackendService.setUseMock(false);
  }, []);

  const responsive = getResponsiveStyles();

  useEffect(() => {
    if (!permission?.granted) {
      requestPermission();
    }
    // Don't check backend on app load - check only when user tries to scan
    // This prevents app from hanging on load
  }, [permission, requestPermission]);

  const takePicture = async () => {
    console.log("takePicture called, cameraRef.current:", !!cameraRef.current);
    if (cameraRef.current) {
      try {
        console.log("Calling takePictureAsync...");
        const photo = await cameraRef.current.takePictureAsync();
        console.log("Photo captured:", photo?.uri);
        // Note: The photo will be mirrored due to the scaleX transform on the camera
        // We're keeping it this way as it's more natural for users to see the correct
        // preview and capture naturally. The backend processes it correctly.
        setPhotoUri(photo!.uri);
        // Try to analyze with backend, fallback to manual grading if unavailable
        const ok = await analyzeCard(photo.uri);
        console.log("Analysis result:", ok);
        if (ok) {
          setHasPhoto(true);
        } else {
          // Backend unavailable - show manual grading immediately
          setHasPhoto(true);
        }
      } catch (error) {
        console.error("takePicture error:", error);
        setAnalysisError("Failed to take photo");
      }
    } else {
      console.log("Camera ref not available");
    }
  };

  const analyzeCard = async (uri: string): Promise<boolean> => {
    setAnalysisError(null);
    setAnalyzing(true);
    console.log("Starting card analysis...");
    console.log("useMockAnalysis:", false);
    try {
      const result = await mlBackendService.analyzeCard(uri);
      console.log("Raw analysis result:", result);
      console.log("Result type:", typeof result);
      console.log("Result.success:", result?.success);
      console.log("Result.psa_grade:", result?.psa_grade);

      if (result && result.success) {
        setAnalysis(result as any);
        // Automatically set the AI-generated grade
        if (result.psa_grade && result.psa_grade.grade) {
          setGrade(result.psa_grade.grade);
          console.log(
            `✅ AI Grade: ${result.psa_grade.grade} (${result.psa_grade.grade_label}) - Confidence: ${(result.psa_grade.confidence * 100).toFixed(0)}%`,
          );
        } else {
          console.warn("No PSA grade found in result:", result);
        }
        return true;
      } else {
        console.error(
          "Analysis failed - result.success is false or null",
          result,
        );
        const msg =
          (result && (result as any).error) ||
          "Could not analyze card. Please try again.";
        if (typeof msg === "string" && msg.toLowerCase().includes("no card")) {
          setAnalysisError(
            "No card detected — ensure the card is fully visible, centered, and well-lit.",
          );
        } else {
          setAnalysisError(msg as string);
        }
        return false;
      }
    } catch (error: unknown) {
      console.error("❌ Analysis error:", error);
      if (error instanceof Error) {
        console.error("Error message:", error.message);
        console.error("Error stack:", error.stack);
      }
      setAnalysisError("Analysis error occurred. Please try again.");
      return false;
    } finally {
      setAnalyzing(false);
    }
  };

  const handleGradeSubmit = async () => {
    if (!grade) {
      setAnalysisError("Please select a grade");
      return;
    }

    try {
      const newCard = {
        grade,
        cardName,
        year,
        photoUri: photoUri ?? undefined,
        scannedDate: new Date().toISOString(),
        // Include AI analysis data if available
        aiAnalysis: analysis ? extractAIAnalysisData(analysis) : undefined,
      };
      await addCard(newCard);
      resetForm();
      setAnalysisError(null); // Clear any previous errors
    } catch {
      setAnalysisError("Failed to save card");
    }
  };

  const extractAIAnalysisData = (analysisResult: any) => {
    try {
      const { surface_condition, centering, edge_corner, image_quality } = analysisResult;
      
      // Extract scratch and crease coordinates
      const scratches = (surface_condition?.scratch_coords || []).map((s: any) => ({
        x: s.x,
        y: s.y,
        severity: s.severity,
        length: s.length,
      }));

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

  const resetForm = () => {
    setGrade(null);
    setCardName("");
    setYear("");
    setPhotoUri(null);
    setHasPhoto(false);
    setAnalysis(null);
  };

  const renderAnalysisResults = () => {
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
    const breakdown = (psa_grade as any)?.breakdown || {};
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
                (analysis as any)?.centering?.score,
                breakdown.centering,
              ),
            )}
          </Text>
          <Text style={styles.resultSmall}>
            Corners:{" "}
            {scoreToTen(
              getScore(
                (analysis as any)?.edge_corner?.corner_score,
                breakdown.corner,
              ),
            )}
          </Text>
          <Text style={styles.resultSmall}>
            Edges:{" "}
            {scoreToTen(
              getScore(
                (analysis as any)?.edge_corner?.edge_score,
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
  };

  if (!permission?.granted) {
    return (
      <View style={styles.container}>
        <Text style={styles.permissionText}>Camera permission is required</Text>
        <TouchableOpacity style={styles.button} onPress={requestPermission}>
          <Text style={styles.buttonText}>Grant Permission</Text>
        </TouchableOpacity>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      {!hasPhoto && (
        <CameraView ref={cameraRef} style={styles.camera} facing="back">
          <View style={styles.cameraOverlay}>
            <View
              style={[
                styles.cardFrame,
                {
                  width: responsive.cardFrameWidth,
                  height: responsive.cardFrameHeight,
                },
              ]}
            />
          </View>
        </CameraView>
      )}

      <ScrollView
        style={[
          styles.controlsContainer,
          hasPhoto && styles.controlsContainerFull,
        ]}
        contentContainerStyle={[
          styles.controlsContent,
          hasPhoto && styles.controlsContentFull,
        ]}
        keyboardShouldPersistTaps="handled"
      >
        {!hasPhoto ? (
          <>
            <TouchableOpacity
              style={[
                styles.captureButton,
                analyzing && styles.captureButtonDisabled,
              ]}
              onPress={takePicture}
              activeOpacity={0.7}
            >
              <Text style={styles.captureButtonText}>📸 Capture Card</Text>
            </TouchableOpacity>
            {analysisError && (
              <Text style={styles.errorText}>{analysisError}</Text>
            )}
          </>
        ) : analyzing ? (
          <View style={styles.analyzingContainer}>
            <View style={styles.spinnerWrapper}>
              <ActivityIndicator size="large" color="#51cf66" />
              <View style={styles.pulseRing} />
            </View>
            <Text style={styles.analyzingText}>🤖 AI analyzing card</Text>
            <Text style={styles.analyzingSubtext}>
              Running AI detection & grading
            </Text>
            <View style={styles.analysisSteps}>
              <Text style={styles.stepText}>📍 Card Detection</Text>
              <Text style={styles.stepText}>🔍 Surface Analysis</Text>
              <Text style={styles.stepText}>⭐ PSA Grade Calculation</Text>
            </View>
            <Text style={styles.estimatedTime}>
              This typically takes 2-3 seconds
            </Text>
          </View>
        ) : (
          <>
            {renderAnalysisResults()}

            <Text style={styles.gradeTitle}>
              {grade ? `✓ AI Grade: ${grade}` : "Rate This Card (1-10)"}
            </Text>
            <Text style={styles.gradeSubtitle}>
              {grade
                ? "Edit below if you want to adjust the AI grade"
                : "Let AI analyze the card for you"}
            </Text>
            <GradeSelector grade={grade} onGradeChange={setGrade} />

            <View style={styles.inputContainer}>
              <Text style={styles.label}>Card Name</Text>
              <Pressable style={styles.input}>
                <Text style={styles.inputText}>{cardName || "Optional"}</Text>
              </Pressable>

              <Text style={styles.label}>Year</Text>
              <Pressable style={styles.input}>
                <Text style={styles.inputText}>{year || "Optional"}</Text>
              </Pressable>
            </View>

            <View style={styles.buttonRow}>
              <TouchableOpacity
                style={[styles.button, styles.secondaryButton]}
                onPress={resetForm}
              >
                <Text style={styles.buttonText}>Retake</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={[styles.button, styles.primaryButton]}
                onPress={handleGradeSubmit}
              >
                <Text style={styles.buttonText}>Submit Grade</Text>
              </TouchableOpacity>
            </View>
          </>
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#000",
  },
  permissionText: {
    color: "#fff",
    fontSize: 16,
  },
  camera: {
    flex: 1,
    scaleX: -1, // Mirror the camera preview to correct mirroring on web
  },
  cameraOverlay: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
  },
  cardFrame: {
    borderWidth: 3,
    borderColor: "#fff",
    borderRadius: 12,
    backgroundColor: "rgba(255,255,255,0.1)",
  },
  controlsContainer: {
    backgroundColor: "#1a1a1a",
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    maxHeight: "55%",
    position: "absolute",
    left: 0,
    right: 0,
    bottom: 0,
  },
  controlsContainerFull: {
    maxHeight: "100%",
    top: 0,
    borderTopLeftRadius: 0,
    borderTopRightRadius: 0,
  },
  controlsContent: {
    paddingHorizontal: 16,
    paddingVertical: 12,
    paddingBottom: 24,
  },
  controlsContentFull: {
    paddingTop: 36,
  },
  captureButton: {
    backgroundColor: "#ff6b6b",
    paddingVertical: 14,
    paddingHorizontal: 16,
    borderRadius: 12,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 12,
  },
  captureButtonDisabled: {
    opacity: 0.5,
  },
  captureButtonText: {
    color: "#fff",
    fontSize: 16,
    fontWeight: "bold",
  },
  helpText: {
    color: "#999",
    textAlign: "center",
    fontSize: 13,
  },
  gradeTitle: {
    color: "#fff",
    fontSize: 18,
    fontWeight: "bold",
    marginTop: 22,
    marginBottom: 4,
    textAlign: "center",
  },
  gradeSubtitle: {
    color: "#999",
    fontSize: 11,
    marginBottom: 12,
    textAlign: "center",
    fontStyle: "italic",
  },
  inputContainer: {
    marginVertical: 12,
  },
  label: {
    color: "#fff",
    fontSize: 12,
    marginBottom: 6,
    fontWeight: "600",
  },
  input: {
    backgroundColor: "#2a2a2a",
    borderRadius: 8,
    padding: 10,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: "#444",
  },
  inputText: {
    color: "#aaa",
  },
  buttonRow: {
    flexDirection: "row",
    gap: 10,
    marginTop: 12,
  },
  button: {
    flex: 1,
    paddingVertical: 10,
    paddingHorizontal: 12,
    borderRadius: 8,
    alignItems: "center",
  },
  primaryButton: {
    backgroundColor: "#51cf66",
  },
  secondaryButton: {
    backgroundColor: "#666",
  },
  buttonText: {
    color: "#fff",
    fontWeight: "bold",
    fontSize: 14,
  },
  analyzingContainer: {
    paddingVertical: 24,
    paddingHorizontal: 16,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "#0a0a0a",
    borderRadius: 16,
    marginBottom: 12,
    borderWidth: 2,
    borderColor: "#51cf66",
  },
  spinnerWrapper: {
    position: "relative",
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 16,
  },
  pulseRing: {
    position: "absolute",
    width: 100,
    height: 100,
    borderRadius: 50,
    borderWidth: 3,
    borderColor: "#51cf66",
    opacity: 0.3,
  },
  analyzingText: {
    color: "#51cf66",
    fontSize: 16,
    fontWeight: "bold",
    marginBottom: 6,
    textAlign: "center",
  },
  analyzingSubtext: {
    color: "#999",
    fontSize: 12,
    marginBottom: 16,
    textAlign: "center",
    fontStyle: "italic",
  },
  analysisSteps: {
    width: "100%",
    backgroundColor: "#1a1a1a",
    borderRadius: 8,
    padding: 12,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: "#333",
  },
  stepText: {
    color: "#bbb",
    fontSize: 12,
    marginBottom: 6,
    textAlign: "center",
    lineHeight: 18,
  },
  estimatedTime: {
    color: "#666",
    fontSize: 11,
    textAlign: "center",
    fontStyle: "italic",
  },
  errorText: {
    color: "#ff6b6b",
    textAlign: "center",
    marginTop: 6,
    fontSize: 12,
  },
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
