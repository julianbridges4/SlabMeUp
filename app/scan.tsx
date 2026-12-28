import { CameraView, useCameraPermissions } from "expo-camera";
import React, { useContext, useEffect, useRef, useState } from "react";
import {
    Pressable,
    ScrollView,
    StyleSheet,
    Text,
    TouchableOpacity,
    View,
    useWindowDimensions,
} from "react-native";
import { GradeSelector } from "../src/components/GradeSelector";
import { AnalysisResults } from "../src/components/scan/AnalysisResults";
import { AnalyzingIndicator } from "../src/components/scan/AnalyzingIndicator";
import { CardContext } from "../src/context/CardContext";
import type { CardAnalysis } from "../src/types/analysis";
import { extractAIAnalysisData } from "../src/utils/analysisMapping";
import { mlBackendService } from "../src/utils/mlBackendService";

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

  const resetForm = () => {
    setGrade(null);
    setCardName("");
    setYear("");
    setPhotoUri(null);
    setHasPhoto(false);
    setAnalysis(null);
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
          <AnalyzingIndicator />
        ) : (
          <>
            <AnalysisResults analysis={analysis} />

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
  errorText: {
    color: "#ff6b6b",
    textAlign: "center",
    marginTop: 6,
    fontSize: 12,
  },
});
