import axios, { AxiosInstance, isAxiosError } from "axios";
import Constants from "expo-constants";
// The legacy expo-file-system API reads files as base64 on native
import * as FileSystem from "expo-file-system/legacy";
import { Platform } from "react-native";
import type { AnalysisResponse, CardAnalysis } from "../types/analysis";
import { compressImage } from "./imageCompression";
import { isNetworkError, isTimeoutError, retryWithBackoff } from "./retryUtils";

export type AnalyzeOutcome =
  | { ok: true; analysis: CardAnalysis }
  | { ok: false; message: string };

const ANALYZE_TIMEOUT_MS = 120000;

/** Errors worth retrying: no response at all, or a server-side failure. */
const isRetryable = (error: unknown): boolean => {
  if (isAxiosError(error)) {
    const status = error.response?.status;
    return status === undefined || status >= 500;
  }
  return true;
};

// Sent as X-API-Key when the backend requires one (SLABMEUP_API_KEY on the server).
// It ships inside the app, so it keeps out casual traffic, not a determined attacker.
const API_KEY = process.env.EXPO_PUBLIC_API_KEY || "";

const createClient = (baseURL: string, timeout: number): AxiosInstance =>
  axios.create({
    baseURL,
    timeout,
    headers: API_KEY ? { "X-API-Key": API_KEY } : undefined,
  });

export class MLBackendService {
  private apiClient: AxiosInstance;
  private healthCheckClient: AxiosInstance;
  private backendUrl: string;

  constructor(backendUrl?: string) {
    const extraBackendUrl = (Constants.expoConfig?.extra as any)?.backendUrl as
      | string
      | undefined;
    this.backendUrl =
      backendUrl ||
      extraBackendUrl ||
      process.env.EXPO_PUBLIC_BACKEND_URL ||
      "http://localhost:8000";
    console.log(
      `[MLBackendService] Backend URL: ${this.backendUrl} (${Platform.OS})`,
    );

    this.apiClient = createClient(this.backendUrl, ANALYZE_TIMEOUT_MS);
    this.healthCheckClient = createClient(this.backendUrl, 5000);
  }

  async healthCheck(): Promise<boolean> {
    try {
      const response = await this.healthCheckClient.get("/health");
      return response.data?.status === "healthy";
    } catch {
      return false;
    }
  }

  /** Upload a photo for full analysis. Never throws. */
  async analyzeCard(imageUri: string): Promise<AnalyzeOutcome> {
    try {
      // Big enough that a thin card border spans enough pixels to measure centering,
      // small enough (a few hundred KB) to upload quickly on a mobile network
      const compressedUri = await compressImage(imageUri, 1200, 1800, 0.7);
      const formData = await this.buildFormData(compressedUri);

      const data = await retryWithBackoff(
        async () => {
          const response = await this.apiClient.post<AnalysisResponse>(
            "/api/batch-analyze",
            formData,
          );
          return response.data;
        },
        {
          maxAttempts: 3,
          initialDelayMs: 2000,
          maxDelayMs: 10000,
          backoffMultiplier: 1.5,
          shouldRetry: isRetryable,
        },
        "Card Analysis",
      );

      if (data.success) {
        return { ok: true, analysis: data };
      }
      return {
        ok: false,
        message: [data.error, data.guidance].filter(Boolean).join(". "),
      };
    } catch (error) {
      console.error("[Backend] Card analysis failed:", error);
      return { ok: false, message: describeError(error) };
    }
  }

  private async buildFormData(uri: string): Promise<FormData> {
    const formData = new FormData();
    if (Platform.OS === "web") {
      const res = await fetch(uri);
      if (!res.ok) {
        throw new Error(`Failed to read photo: ${res.status} ${res.statusText}`);
      }
      formData.append("file", await res.blob(), "card.jpg");
    } else {
      // Sent as a data URI; the backend decodes it
      const base64 = await FileSystem.readAsStringAsync(uri, {
        encoding: FileSystem.EncodingType.Base64,
      });
      formData.append("file", {
        uri: `data:image/jpeg;base64,${base64}`,
        type: "image/jpeg",
        name: "card.jpg",
      } as any);
    }
    return formData;
  }

  setBackendUrl(url: string): void {
    this.backendUrl = url;
    this.apiClient = createClient(url, ANALYZE_TIMEOUT_MS);
    this.healthCheckClient = createClient(url, 5000);
  }
}

function describeError(error: unknown): string {
  if (isAxiosError(error)) {
    const detail = (error.response?.data as any)?.detail;
    if (error.response && typeof detail === "string") {
      return `Analysis failed: ${detail}`;
    }
  }
  if (isTimeoutError(error)) {
    return "The analysis timed out. Check that the backend is running, then try again.";
  }
  if (isNetworkError(error)) {
    return "Couldn't reach the analysis server. Check that it's running and that this device can reach it.";
  }
  return "Analysis failed. You can still grade the card yourself.";
}

export const mlBackendService = new MLBackendService();
