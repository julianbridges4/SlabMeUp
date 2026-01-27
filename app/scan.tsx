import { CameraView, useCameraPermissions } from "expo-camera";
import React, { useContext, useEffect, useRef, useState } from "react";
import {
    ActivityIndicator,
    Alert,
    Pressable,
    StyleSheet,
    Text,
    TouchableOpacity,
    View,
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
  const [backendAvailable, setBackendAvailable] = useState(true);

  useEffect(() => {
    if (!permission?.granted) {
      requestPermission();
    }

    // Check backend availability (non-blocking)
    checkBackendHealth();
  }, [permission, requestPermission]);

  const checkBackendHealth = async () => {
    try {
      const available = await mlBackendService.healthCheck();
      setBackendAvailable(available);
      if (available) {
        console.log("Backend is available for analysis");
      } else {
        console.log("Backend unavailable - manual grading mode");
      }
    } catch (error) {
      console.error("Error checking backend:", error);
      setBackendAvailable(false);
    }
  };

  const takePicture = async () => {
    if (cameraRef.current) {
      try {
        const photo = await cameraRef.current.takePictureAsync();
        setPhotoUri(photo!.uri);
        setHasPhoto(true);

        // Automatically analyze if backend is available
        if (backendAvailable) {
          await analyzeCard(photo!.uri);
        }
      } catch {
        Alert.alert("Error", "Failed to take photo");
      }
    }
  };

  const analyzeCard = async (uri: string) => {
    if (!backendAvailable) return;

    setAnalyzing(true);
    try {
      const result = await mlBackendService.analyzeCard(uri);

      if (result && result.success) {
        setAnalysis(result as any);
      } else {
        Alert.alert("Analysis", "Could not analyze card. Please try again.");
      }
    } catch (error: unknown) {
      console.error("Analysis error:", error);
    } finally {
      setAnalyzing(false);
    }
  };

  const handleGradeSubmit = async () => {
    if (!grade) {
      Alert.alert("Error", "Please select a grade");
      return;
    }

    try {
      const newCard = {
        grade,
        cardName,
        year,
        photoUri: photoUri ?? undefined,
        scannedDate: new Date().toISOString(),
      };
      await addCard(newCard);
      Alert.alert("Success", "Card graded and saved!");
      resetForm();
    } catch {
      Alert.alert("Error", "Failed to save card");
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

    const { detection, image_quality, surface_condition } = analysis;

    return (
      <View style={styles.analysisContainer}>
        <Text style={styles.analysisTitle}>AI Analysis Results</Text>

        {/* Detection Results */}
        <View style={styles.resultSection}>
          <Text style={styles.resultLabel}>Card Detection</Text>
          <Text style={styles.resultValue}>
            Confidence: {(detection.confidence * 100).toFixed(0)}%
          </Text>
          <Text style={styles.resultValue}>
            Tilt: {detection.tilt_angle.toFixed(1)}°
          </Text>
        </View>

        {/* Image Quality */}
        <View style={styles.resultSection}>
          <Text style={styles.resultLabel}>Image Quality</Text>
          <Text style={styles.resultValue}>
            Overall: {(image_quality.quality_score * 100).toFixed(0)}%
          </Text>
          <Text style={styles.resultSmall}>
            Sharpness: {(image_quality.sharpness * 100).toFixed(0)}%
          </Text>
          <Text style={styles.resultSmall}>
            Contrast: {(image_quality.contrast * 100).toFixed(0)}%
          </Text>
        </View>

        {/* Surface Condition */}
        <View style={styles.resultSection}>
          <Text style={styles.resultLabel}>Surface Condition</Text>
          <Text style={styles.resultValue}>
            Score: {(surface_condition.condition_score * 100).toFixed(0)}/100
          </Text>
          <Text style={styles.resultSmall}>
            Damage: {surface_condition.damage_percentage.toFixed(1)}%
          </Text>
          {surface_condition.scratches_found && (
            <Text style={[styles.resultSmall, { color: "#ff6b6b" }]}>
              ⚠ Scratches detected
            </Text>
          )}
          {surface_condition.creases_found && (
            <Text style={[styles.resultSmall, { color: "#ff6b6b" }]}>
              ⚠ Creases detected
            </Text>
          )}
        </View>

        {/* Recommendations */}
        {surface_condition.recommendations.length > 0 && (
          <View style={styles.resultSection}>
            <Text style={styles.resultLabel}>Recommendations</Text>
            {surface_condition.recommendations.map((rec, idx) => (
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
      <CameraView ref={cameraRef} style={styles.camera} facing="back">
        <View style={styles.cameraOverlay}>
          <View style={styles.cardFrame} />
        </View>
      </CameraView>

      <View style={styles.controlsContainer}>
        {!hasPhoto ? (
          <>
            <TouchableOpacity
              style={styles.captureButton}
              onPress={takePicture}
              disabled={analyzing}
            >
              <Text style={styles.captureButtonText}>📸 Capture Card</Text>
            </TouchableOpacity>
            <Text style={styles.helpText}>
              {backendAvailable
                ? "AI-powered analysis enabled"
                : "Backend unavailable - manual grading only"}
            </Text>
          </>
        ) : analyzing ? (
          <View style={styles.analyzingContainer}>
            <ActivityIndicator size="large" color="#51cf66" />
            <Text style={styles.analyzingText}>Analyzing card...</Text>
          </View>
        ) : (
          <>
            {renderAnalysisResults()}

            <Text style={styles.gradeTitle}>Rate This Card (1-10)</Text>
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
      </View>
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
  cameraOverlay: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
  },
  cardFrame: {
    width: 280,
    height: 400,
    borderWidth: 3,
    borderColor: "#fff",
    borderRadius: 12,
    backgroundColor: "rgba(255,255,255,0.1)",
  },
  controlsContainer: {
    backgroundColor: "#1a1a1a",
    padding: 20,
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
  },
  captureButton: {
    backgroundColor: "#ff6b6b",
    padding: 16,
    borderRadius: 12,
    alignItems: "center",
    marginBottom: 12,
  },
  captureButtonText: {
    color: "#fff",
    fontSize: 18,
    fontWeight: "bold",
  },
  helpText: {
    color: "#999",
    textAlign: "center",
    fontSize: 14,
  },
  gradeTitle: {
    color: "#fff",
    fontSize: 20,
    fontWeight: "bold",
    marginBottom: 16,
    textAlign: "center",
  },
  inputContainer: {
    marginVertical: 16,
  },
  label: {
    color: "#fff",
    fontSize: 14,
    marginBottom: 8,
    fontWeight: "600",
  },
  input: {
    backgroundColor: "#2a2a2a",
    borderRadius: 8,
    padding: 12,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: "#444",
  },
  inputText: {
    color: "#aaa",
  },
  buttonRow: {
    flexDirection: "row",
    gap: 12,
    marginTop: 16,
  },
  button: {
    flex: 1,
    padding: 12,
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
    fontSize: 16,
  },
  analyzingContainer: {
    paddingVertical: 20,
    alignItems: "center",
    justifyContent: "center",
  },
  analyzingText: {
    color: "#51cf66",
    fontSize: 16,
    fontWeight: "bold",
    marginTop: 12,
  },
  analysisContainer: {
    backgroundColor: "#0a0a0a",
    borderRadius: 12,
    padding: 16,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: "#333",
  },
  analysisTitle: {
    color: "#51cf66",
    fontSize: 18,
    fontWeight: "bold",
    marginBottom: 12,
  },
  resultSection: {
    marginBottom: 12,
    paddingBottom: 12,
    borderBottomWidth: 1,
    borderBottomColor: "#333",
  },
  resultLabel: {
    color: "#999",
    fontSize: 12,
    fontWeight: "600",
    marginBottom: 4,
    textTransform: "uppercase",
  },
  resultValue: {
    color: "#51cf66",
    fontSize: 14,
    fontWeight: "bold",
    marginBottom: 2,
  },
  resultSmall: {
    color: "#bbb",
    fontSize: 12,
    marginBottom: 2,
    marginLeft: 8,
  },
});
