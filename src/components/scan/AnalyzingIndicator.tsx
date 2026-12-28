import React from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";

/** Shown while the backend is analyzing a photo. */
export function AnalyzingIndicator() {
  return (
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
  );
}

const styles = StyleSheet.create({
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
});
