import { CameraView, useCameraPermissions } from "expo-camera";
import React, { useContext, useEffect, useRef, useState } from "react";
import {
    Platform,
    ScrollView,
    StyleSheet,
    Text,
    TextInput,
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
import { persistCardImages } from "../src/utils/cardImages";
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
  const [capturing, setCapturing] = useState(false);
  const [saving, setSaving] = useState(false);
  const { width: windowWidth } = useWindowDimensions();

  // Card guide frame in the camera view (2.5 x 3.5 in card, slightly taller for margin)
  const cardFrameWidth = Math.min(windowWidth * 0.85, 350);
  const cardFrameHeight = cardFrameWidth * 1.4;

  useEffect(() => {
    if (!permission?.granted) {
      requestPermission();
    }
  }, [permission, requestPermission]);

  const takePicture = async () => {
    if (!cameraRef.current || capturing) return;
    setCapturing(true);
    setAnalysisError(null);
    try {
      const photo = await cameraRef.current.takePictureAsync();
      setPhotoUri(photo.uri);
      setHasPhoto(true); // show the analyzing view right away
      await analyzeCard(photo.uri);
    } catch (error) {
      console.error("takePicture error:", error);
      setAnalysisError("Failed to take photo");
    } finally {
      setCapturing(false);
    }
  };

  const analyzeCard = async (uri: string) => {
    setAnalyzing(true);
    try {
      const outcome = await mlBackendService.analyzeCard(uri);
      if (outcome.ok) {
        setAnalysis(outcome.analysis);
        setGrade(outcome.analysis.psa_grade.grade);
      } else {
        // Manual grading still works; tell the user why there's no AI grade
        setAnalysisError(outcome.message);
      }
    } finally {
      setAnalyzing(false);
    }
  };

  const handleGradeSubmit = async () => {
    if (!grade) {
      setAnalysisError("Please select a grade");
      return;
    }
    if (saving) return;
    setSaving(true);
    try {
      const images = await persistCardImages(photoUri, analysis?.centered_crop);
      await addCard({
        grade,
        cardName: cardName.trim() || undefined,
        year: year.trim() || undefined,
        ...images,
        scannedDate: new Date().toISOString(),
        aiAnalysis: analysis ? extractAIAnalysisData(analysis) : undefined,
      });
      resetForm();
    } catch (error) {
      console.error("Failed to save card:", error);
      setAnalysisError("Failed to save card");
    } finally {
      setSaving(false);
    }
  };

  const resetForm = () => {
    setGrade(null);
    setCardName("");
    setYear("");
    setPhotoUri(null);
    setHasPhoto(false);
    setAnalysis(null);
    setAnalysisError(null);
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
        <CameraView
          ref={cameraRef}
          style={[styles.camera, Platform.OS === "web" && styles.cameraMirrored]}
          facing="back"
        >
          <View style={styles.cameraOverlay}>
            <View
              style={[
                styles.cardFrame,
                {
                  width: cardFrameWidth,
                  height: cardFrameHeight,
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
                capturing && styles.captureButtonDisabled,
              ]}
              onPress={takePicture}
              disabled={capturing}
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
            {analysisError && (
              <Text style={styles.errorText}>{analysisError}</Text>
            )}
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
              <TextInput
                style={[styles.input, styles.inputText]}
                value={cardName}
                onChangeText={setCardName}
                placeholder="Optional"
                placeholderTextColor="#666"
                returnKeyType="next"
              />

              <Text style={styles.label}>Year</Text>
              <TextInput
                style={[styles.input, styles.inputText]}
                value={year}
                onChangeText={setYear}
                placeholder="Optional"
                placeholderTextColor="#666"
                keyboardType="number-pad"
                maxLength={4}
              />
            </View>

            <View style={styles.buttonRow}>
              <TouchableOpacity
                style={[styles.button, styles.secondaryButton]}
                onPress={resetForm}
              >
                <Text style={styles.buttonText}>Retake</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={[styles.button, styles.primaryButton, saving && styles.captureButtonDisabled]}
                onPress={handleGradeSubmit}
                disabled={saving}
              >
                <Text style={styles.buttonText}>{saving ? "Saving..." : "Submit Grade"}</Text>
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
  },
  cameraMirrored: {
    // Webcams face the user; mirroring the preview makes moving the card feel natural
    transform: [{ scaleX: -1 }],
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
