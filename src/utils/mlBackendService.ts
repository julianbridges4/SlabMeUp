import axios, { AxiosInstance } from "axios";
import Constants from "expo-constants";
import { Platform } from "react-native";
// Use the legacy expo-file-system API on native platforms to avoid deprecation runtime errors
// On web we'll fetch the image URI directly into a Blob
import * as FileSystem from "expo-file-system/legacy";
import FormData from "form-data";
import { getImageFileSize } from "./imageCompression";
import { isNetworkError, isTimeoutError, retryWithBackoff } from "./retryUtils";

interface CardAnalysisResult {
  success: boolean;
  detection: {
    card_detected: boolean;
    confidence: number;
    boundaries: {
      x: number;
      y: number;
      width: number;
      height: number;
    };
    tilt_angle: number;
  };
  image_quality: {
    contrast: number;
    brightness: number;
    sharpness: number;
    noise_level: number;
    quality_score: number;
  };
  surface_condition: {
    condition_score: number;
    scratches_found: boolean;
    creases_found: boolean;
    damage_percentage: number;
    recommendations: string[];
  };
  psa_grade: {
    grade: number;
    grade_label: string;
    confidence: number;
    overall_score: number;
    breakdown: {
      surface_condition: number;
      contrast: number;
      sharpness: number;
      brightness: number;
      tilt: number;
      noise: number;
    };
    reasoning: string;
  };
  centered_crop?: string;
  processed_image?: string;
}

interface PSAGradeResult {
  success: boolean;
  grade: number;
  grade_label: string;
  confidence: number;
  overall_score: number;
  breakdown: {
    surface_condition: number;
    contrast: number;
    sharpness: number;
    brightness: number;
    tilt: number;
    noise: number;
  };
  reasoning: string;
}

interface OnDeviceResult {
  detected: boolean;
  confidence: number;
  boundaries?: {
    x: number;
    y: number;
    width: number;
    height: number;
  };
  quality_score: number;
  is_on_device: boolean;
}

export class MLBackendService {
  private apiClient: AxiosInstance;
  private healthCheckClient: AxiosInstance;
  private backendUrl: string;
  private useMock: boolean = false; // Set to true to use mock endpoint for testing

  constructor(backendUrl?: string) {
    // Use platform-specific backend URL:
    if (backendUrl) {
      this.backendUrl = backendUrl;
    } else {
      const extraBackendUrl = (Constants.expoConfig?.extra as any)
        ?.backendUrl as string | undefined;
      const envBackendUrl = process.env.EXPO_PUBLIC_BACKEND_URL;
      this.backendUrl =
        extraBackendUrl || envBackendUrl || "http://localhost:8000";
    }

    console.log(
      `[MLBackendService] Initialized with URL: ${this.backendUrl} (Platform: ${Platform.OS})`,
    );

    // Main client for analysis (long timeout)
    this.apiClient = axios.create({
      baseURL: this.backendUrl,
      timeout: 300000, // 5 minutes - very generous for backend processing
    });

    // Separate client for health checks (quick timeout)
    this.healthCheckClient = axios.create({
      baseURL: this.backendUrl,
      timeout: 5000, // 5 seconds for quick health check
    });
  }

  /**
   * Toggle between mock analysis and real backend
   * Set to true to test UI without waiting for ML models
   */
  setUseMock(useMock: boolean): void {
    this.useMock = useMock;
    console.log(`[Backend] Mock mode: ${useMock ? "ENABLED" : "DISABLED"}`);
  }

  /**
   * Check if currently using mock endpoint
   */
  isUsingMock(): boolean {
    return this.useMock;
  }

  async healthCheck(): Promise<boolean> {
    try {
      console.log(`Checking backend health at: ${this.backendUrl}/health`);
      const response = await this.healthCheckClient.get("/health");
      console.log("✅ Backend health check passed");
      return response.data.status === "healthy";
    } catch {
      // Silently return false - backend unavailable is expected when not running
      // App will gracefully fall back to manual grading mode
      return false;
    }
  }

  async analyzeCard(imageUri: string): Promise<CardAnalysisResult | null> {
    try {
      console.log(`[Backend] Analyzing card from URI: ${imageUri}`);
      console.log(`[Backend] Backend URL: ${this.backendUrl}`);

      // For mock mode, use simple GET endpoint that requires no file upload
      if (this.useMock) {
        console.log(`[Backend] Mock mode - using simple GET endpoint`);
        try {
          const response = await this.apiClient.get(
            "/api/batch-analyze-mock-simple",
            {
              timeout: 5000, // 5 seconds for simple mock
            },
          );
          console.log(`[Backend] Mock response received:`, response.data);
          return response.data;
        } catch (error) {
          console.error("[Backend] Mock endpoint error:", error);
          return null;
        }
      }

      // Real analysis continues below...
      // Compress image to reduce payload size (critical for avoiding timeouts)
      console.log(`[Backend] Compressing image to reduce payload...`);
      const { compressImage } = await import("./imageCompression");
      const compressedUri = await compressImage(imageUri, 640, 960, 0.6); // Aggressive compression

      // Check file size
      const fileSize = await getImageFileSize(compressedUri);
      const fileSizeMB = (fileSize / (1024 * 1024)).toFixed(2);
      console.log(`[Backend] File size: ${fileSizeMB}MB`);

      // Use retry logic for the entire analysis operation
      const result = await retryWithBackoff(
        async () => {
          let blob: Blob;
          // Use full analysis endpoint when not in mock mode
          const endpoint = this.useMock
            ? "/api/batch-analyze-mock"
            : "/api/batch-analyze";
          console.log(`[Backend] Platform.OS: ${Platform.OS}`);
          console.log(`[Backend] Using endpoint: ${endpoint}`);

          if (Platform.OS === "web") {
            // On web, FileSystem.readAsStringAsync is not available - fetch the image URI directly
            console.log(
              "[Backend] Running on web - fetching image URI as blob",
            );
            const res = await fetch(compressedUri);
            if (!res.ok) {
              throw new Error(
                `Failed to fetch image from uri: ${res.status} ${res.statusText}`,
              );
            }
            blob = await res.blob();
            console.log(
              `[Backend] Blob obtained from fetch (${(blob.size / 1024).toFixed(1)}KB)`,
            );
          } else {
            // Native path (iOS/Android) - read file and pass base64 to FormData
            console.log(
              `[Backend] Native platform - reading file as base64: ${compressedUri}`,
            );

            try {
              // Read file as base64 from the file URI
              const base64Data = await FileSystem.readAsStringAsync(
                compressedUri,
                {
                  encoding: FileSystem.EncodingType.Base64,
                },
              );
              console.log(
                `[Backend] File read as base64, size: ${(base64Data.length / 1024).toFixed(1)}KB`,
              );

              // On React Native, FormData can accept base64 strings directly
              // Convert base64 to a data URI that FormData can handle
              const dataUri = `data:image/jpeg;base64,${base64Data}`;

              const formData = new FormData();
              formData.append("file", {
                uri: dataUri,
                type: "image/jpeg",
                name: "card.jpg",
              } as any);
              console.log(
                `[Backend] FormData prepared with data URI, sending to ${this.backendUrl}${endpoint}`,
              );
              console.log(
                `[Backend] Using ${this.useMock ? "MOCK" : "REAL"} endpoint`,
              );

              // Send to backend with appropriate timeout
              const response = await this.apiClient.post(endpoint, formData, {
                timeout: this.useMock ? 10000 : 120000, // 10 seconds for mock, 120 seconds for full analysis
                headers: {
                  // Let axios handle multipart/form-data
                },
              });

              console.log(`[Backend] Response received:`, response.data);
              console.log(`[Backend] Response status:`, response.status);
              console.log(`[Backend] Response type:`, typeof response.data);
              console.log(
                `[Backend] Response.data.success:`,
                response.data?.success,
              );
              console.log(
                `[Backend] Full response object keys:`,
                Object.keys(response.data || {}),
              );
              return response.data;
            } catch (fileReadError) {
              console.error(
                `[Backend] Failed to read/send file: ${fileReadError}`,
              );
              throw fileReadError;
            }
          }

          // Web path - use blob from fetch
          const formData = new FormData();
          formData.append("file", blob as any, "card.jpg");
          console.log(
            `[Backend] FormData prepared with blob, sending to ${this.backendUrl}${endpoint}`,
          );
          console.log(
            `[Backend] Using ${this.useMock ? "MOCK" : "REAL"} endpoint`,
          );

          // Send to backend with appropriate timeout
          const response = await this.apiClient.post(endpoint, formData, {
            timeout: this.useMock ? 10000 : 120000, // 10 seconds for mock, 120 seconds for full analysis
            headers: {
              // Let axios set the correct multipart boundary; do not force Content-Type here for web
            },
          });

          console.log(`[Backend] Response received (web):`, response.data);
          console.log(`[Backend] Response status (web):`, response.status);
          console.log(
            `[Backend] Response.data.success (web):`,
            response.data?.success,
          );
          return response.data;
        },
        {
          maxAttempts: 3,
          initialDelayMs: 2000,
          maxDelayMs: 10000,
          backoffMultiplier: 1.5,
        },
        "Card Analysis",
      );

      return result;
    } catch (error) {
      console.error("❌ Card analysis failed:", error);
      if (error instanceof Error) {
        console.error("Error message:", error.message);
        console.error("Error name:", error.name);
        if (isTimeoutError(error)) {
          console.error(
            "Timeout during analysis - image may be too large or backend is slow. Try retaking with better lighting.",
          );
        } else if (isNetworkError(error)) {
          console.error(
            "Network error - check if iPhone and PC are on the same WiFi network.",
          );
        }
      } else {
        console.error("Non-Error object thrown:", JSON.stringify(error));
      }
      return null;
    }
  }

  async detectCardBoundaries(imageUri: string): Promise<OnDeviceResult | null> {
    try {
      let blob: Blob;
      if (Platform.OS === "web") {
        const res = await fetch(imageUri);
        if (!res.ok) throw new Error(`Failed to fetch image: ${res.status}`);
        blob = await res.blob();
      } else {
        const fileData = await FileSystem.readAsStringAsync(imageUri, {
          encoding: "base64",
        });
        blob = await this.base64ToBlob(fileData, "image/jpeg");
      }
      const formData = new FormData();
      formData.append("file", blob as any, "card.jpg");

      const response = await this.apiClient.post("/api/detect-card", formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });

      return response.data;
    } catch (error) {
      console.error("Card detection failed:", error);
      return null;
    }
  }

  async analyzeSurface(imageUri: string) {
    try {
      let blob: Blob;
      if (Platform.OS === "web") {
        const res = await fetch(imageUri);
        if (!res.ok) throw new Error(`Failed to fetch image: ${res.status}`);
        blob = await res.blob();
      } else {
        const fileData = await FileSystem.readAsStringAsync(imageUri, {
          encoding: "base64",
        });
        blob = await this.base64ToBlob(fileData, "image/jpeg");
      }
      const formData = new FormData();
      formData.append("file", blob as any, "card.jpg");

      const response = await this.apiClient.post(
        "/api/analyze-surface",
        formData,
        {
          headers: {
            "Content-Type": "multipart/form-data",
          },
        },
      );

      return response.data;
    } catch (error) {
      console.error("Surface analysis failed:", error);
      return null;
    }
  }

  async preprocessImage(imageUri: string) {
    try {
      let blob: Blob;
      if (Platform.OS === "web") {
        const res = await fetch(imageUri);
        if (!res.ok) throw new Error(`Failed to fetch image: ${res.status}`);
        blob = await res.blob();
      } else {
        const fileData = await FileSystem.readAsStringAsync(imageUri, {
          encoding: "base64",
        });
        blob = await this.base64ToBlob(fileData, "image/jpeg");
      }
      const formData = new FormData();
      formData.append("file", blob as any, "card.jpg");

      const response = await this.apiClient.post(
        "/api/preprocess-image",
        formData,
        {
          headers: {
            "Content-Type": "multipart/form-data",
          },
        },
      );

      return response.data;
    } catch (error) {
      console.error("Image preprocessing failed:", error);
      return null;
    }
  }

  async estimateGrade(imageUri: string): Promise<PSAGradeResult | null> {
    try {
      let blob: Blob;
      if (Platform.OS === "web") {
        const res = await fetch(imageUri);
        if (!res.ok) throw new Error(`Failed to fetch image: ${res.status}`);
        blob = await res.blob();
      } else {
        const fileData = await FileSystem.readAsStringAsync(imageUri, {
          encoding: "base64",
        });
        blob = await this.base64ToBlob(fileData, "image/jpeg");
      }
      const formData = new FormData();
      formData.append("file", blob as any, "card.jpg");

      const response = await this.apiClient.post(
        "/api/estimate-grade",
        formData,
        {
          headers: {
            "Content-Type": "multipart/form-data",
          },
        },
      );

      return response.data;
    } catch (error) {
      console.error("Grade estimation failed:", error);
      return null;
    }
  }

  private async base64ToBlob(base64: string, mimeType: string): Promise<Blob> {
    const binary = atob(base64);
    const array = [];
    for (let i = 0; i < binary.length; i++) {
      array.push(binary.charCodeAt(i));
    }
    return new Blob([new Uint8Array(array)], { type: mimeType });
  }

  setBackendUrl(url: string) {
    this.backendUrl = url;
    this.apiClient = axios.create({
      baseURL: url,
      timeout: 30000,
    });
  }
}

export const mlBackendService = new MLBackendService();
