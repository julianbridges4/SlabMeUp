import * as FileSystem from "expo-file-system/legacy";
import { Image, Platform } from "react-native";

/**
 * Compress and resize image to reduce upload time
 * Target: max 800x1200px and 70% quality to keep file size under 500KB
 */
export async function compressImage(
  imageUri: string,
  maxWidth: number = 800,
  maxHeight: number = 1200,
  quality: number = 0.65,
): Promise<string> {
  try {
    console.log(`[ImageCompression] Starting compression of ${imageUri}`);

    // Get original dimensions
    const dimensions = await new Promise<{ width: number; height: number }>(
      (resolve, reject) => {
        Image.getSize(
          imageUri,
          (width, height) => {
            console.log(
              `[ImageCompression] Original dimensions: ${width}x${height}`,
            );
            resolve({ width, height });
          },
          reject,
        );
      },
    );

    const { width, height } = dimensions;

    // Calculate new dimensions maintaining aspect ratio
    let newWidth = width;
    let newHeight = height;

    if (width > maxWidth) {
      newWidth = maxWidth;
      newHeight = (height * maxWidth) / width;
    }

    if (newHeight > maxHeight) {
      newHeight = maxHeight;
      newWidth = (width * maxHeight) / height;
    }

    // Only compress if image is larger than target
    if (newWidth >= width && newHeight >= height) {
      console.log(
        `[ImageCompression] Image already small enough, using original`,
      );
      return imageUri;
    }

    console.log(
      `[ImageCompression] Resizing from ${width}x${height} to ${Math.round(newWidth)}x${Math.round(newHeight)}`,
    );

    // For web, we can't use expo-image-manipulator, so return original
    // Web images are already optimized by the browser
    if (Platform.OS === "web") {
      console.log(`[ImageCompression] Web platform - skipping compression`);
      return imageUri;
    }

    // For native, use ImageManipulator if available
    try {
      const { manipulateAsync, SaveFormat } = require("expo-image-manipulator");
      const result = await manipulateAsync(
        imageUri,
        [
          {
            resize: {
              width: Math.round(newWidth),
              height: Math.round(newHeight),
            },
          },
        ],
        { compress: quality, format: SaveFormat.JPEG },
      );

      console.log(`[ImageCompression] Compression successful: ${result.uri}`);
      return result.uri;
    } catch {
      console.warn(
        `[ImageCompression] Image manipulation not available, using original`,
      );
      return imageUri;
    }
  } catch (error) {
    console.error("[ImageCompression] Compression failed:", error);
    // Return original URI on error
    return imageUri;
  }
}

/**
 * Get approximate file size in bytes
 */
export async function getImageFileSize(imageUri: string): Promise<number> {
  try {
    if (Platform.OS === "web") {
      // For web, estimate based on image dimensions
      return new Promise((resolve) => {
        Image.getSize(
          imageUri,
          (width, height) => {
            // Rough estimate: (width * height * 1.5 bytes average for JPEG)
            const estimatedBytes =
              Math.ceil((width * height * 1.5) / 1000) * 1000;
            resolve(estimatedBytes);
          },
          () => resolve(1 * 1024 * 1024), // 1MB default
        );
      });
    } else {
      // For native, try to get actual file size
      try {
        const fileInfo = await FileSystem.getInfoAsync(imageUri);
        if (fileInfo.exists && fileInfo.size) {
          return fileInfo.size;
        }
      } catch {
        // Fall through to estimate
      }

      return new Promise((resolve) => {
        Image.getSize(
          imageUri,
          (width, height) => {
            const estimatedBytes =
              Math.ceil((width * height * 1.5) / 1000) * 1000;
            resolve(estimatedBytes);
          },
          () => resolve(1 * 1024 * 1024),
        );
      });
    }
  } catch (error) {
    console.error("[ImageCompression] Failed to get file size:", error);
    return 1 * 1024 * 1024; // Default to 1MB
  }
}
