// Card photos live in the app's document directory. Camera URIs point into a cache
// the OS may clear, so saved cards must never keep them.
import * as FileSystem from "expo-file-system/legacy";
import { Platform } from "react-native";
import type { Card } from "../types/card";

const CARD_DIR = `${FileSystem.documentDirectory ?? ""}cards/`;

export interface SavedImages {
  photoUri?: string;
  cropUri?: string;
}

/** Copy the photo and write the card crop (base64 JPEG) to permanent storage. */
export async function persistCardImages(
  photoUri: string | null,
  cropBase64: string | undefined,
): Promise<SavedImages> {
  if (Platform.OS === "web") {
    // No file system on web: keep the photo URI, store the crop inline
    return {
      photoUri: photoUri ?? undefined,
      cropUri: cropBase64 ? `data:image/jpeg;base64,${cropBase64}` : undefined,
    };
  }

  await FileSystem.makeDirectoryAsync(CARD_DIR, { intermediates: true });
  const stem = `${CARD_DIR}${Date.now()}`;
  const saved: SavedImages = {};
  if (photoUri) {
    saved.photoUri = `${stem}-photo.jpg`;
    await FileSystem.copyAsync({ from: photoUri, to: saved.photoUri });
  }
  if (cropBase64) {
    saved.cropUri = `${stem}-crop.jpg`;
    await FileSystem.writeAsStringAsync(saved.cropUri, cropBase64, {
      encoding: FileSystem.EncodingType.Base64,
    });
  }
  return saved;
}

// Names persistCardImages gives its files: <timestamp>-photo.jpg, <timestamp>-crop.jpg
const SAVED_IMAGE = /\/cards\/(\d+-(?:photo|crop)\.jpg)$/;

/**
 * Where a saved card image is now. iOS moves the app's data folder when the app
 * (or Expo Go) is updated, so a full path saved earlier goes stale; files this
 * module wrote are found again by name in the current folder. Other URIs pass
 * through unchanged.
 */
export function resolveCardImageUri(uri: string | undefined): string | undefined {
  if (!uri || Platform.OS === "web") return uri;
  const match = SAVED_IMAGE.exec(uri);
  return match ? `${CARD_DIR}${match[1]}` : uri;
}

/** The card with its image paths pointing at the current data folder. */
export function withCurrentImagePaths(card: Card): Card {
  return {
    ...card,
    photoUri: resolveCardImageUri(card.photoUri),
    cropUri: resolveCardImageUri(card.cropUri),
  };
}

/** Delete a card's image files. Only touches files this module created. */
export async function deleteCardImages(card: Card): Promise<void> {
  if (Platform.OS === "web") return;
  for (const uri of [card.photoUri, card.cropUri]) {
    if (uri?.startsWith(CARD_DIR)) {
      await FileSystem.deleteAsync(uri, { idempotent: true }).catch((e) =>
        console.warn("Couldn't delete card image:", e),
      );
    }
  }
}
