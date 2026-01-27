import axios, { AxiosInstance } from "axios";
import * as FileSystem from "expo-file-system";
import FormData from "form-data";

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
  centered_crop?: string;
  processed_image?: string;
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
  private backendUrl: string;

  constructor(backendUrl: string = "http://192.168.50.70:8000") {
    this.backendUrl = backendUrl;
    this.apiClient = axios.create({
      baseURL: backendUrl,
      timeout: 60000, // Increased from 30s to 60s for slower networks
    });
  }

  async healthCheck(): Promise<boolean> {
    try {
      console.log(`Checking backend health at: ${this.backendUrl}/health`);
      const response = await this.apiClient.get("/health", {
        timeout: 15000, // 15s timeout for health check
      });
      console.log("Backend health check passed");
      return response.data.status === "healthy";
    } catch (error) {
      console.error("Backend health check failed:", error);
      return false;
    }
  }

  async analyzeCard(imageUri: string): Promise<CardAnalysisResult | null> {
    try {
      // Read image file
      const fileData = await FileSystem.readAsStringAsync(imageUri, {
        encoding: "base64",
      });

      // Convert base64 to blob
      const blob = await this.base64ToBlob(fileData, "image/jpeg");

      // Create FormData
      const formData = new FormData();
      formData.append("file", blob, "card.jpg");

      // Send to backend
      const response = await this.apiClient.post(
        "/api/batch-analyze",
        formData,
        {
          headers: {
            "Content-Type": "multipart/form-data",
          },
        },
      );

      return response.data;
    } catch (error) {
      console.error("Card analysis failed:", error);
      return null;
    }
  }

  async detectCardBoundaries(imageUri: string): Promise<OnDeviceResult | null> {
    try {
      const fileData = await FileSystem.readAsStringAsync(imageUri, {
        encoding: "base64",
      });

      const blob = await this.base64ToBlob(fileData, "image/jpeg");
      const formData = new FormData();
      formData.append("file", blob, "card.jpg");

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
      const fileData = await FileSystem.readAsStringAsync(imageUri, {
        encoding: "base64",
      });

      const blob = await this.base64ToBlob(fileData, "image/jpeg");
      const formData = new FormData();
      formData.append("file", blob, "card.jpg");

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
      const fileData = await FileSystem.readAsStringAsync(imageUri, {
        encoding: "base64",
      });

      const blob = await this.base64ToBlob(fileData, "image/jpeg");
      const formData = new FormData();
      formData.append("file", blob, "card.jpg");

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
