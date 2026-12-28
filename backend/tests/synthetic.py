"""Synthetic card photos with known geometry, for tests."""

import io

import cv2
import numpy as np
from PIL import Image

CARD_W, CARD_H = 500, 700  # 2.5 x 3.5 in proportions


def make_card(left=30, right=50, top=40, bottom=40, seed=0) -> np.ndarray:
    """A white-bordered card whose printed area sits at the given border widths (px)."""
    rng = np.random.default_rng(seed)
    card = np.full((CARD_H, CARD_W, 3), 245, np.uint8)
    art = card[top:CARD_H - bottom, left:CARD_W - right]
    # Blocky colorful "artwork" so the printed area has strong internal texture
    for _ in range(60):
        h, w = art.shape[:2]
        x0, y0 = rng.integers(0, w - 20), rng.integers(0, h - 20)
        x1, y1 = x0 + rng.integers(20, 120), y0 + rng.integers(20, 120)
        color = tuple(int(c) for c in rng.integers(20, 200, 3))
        cv2.rectangle(art, (int(x0), int(y0)), (int(x1), int(y1)), color, -1)
    cv2.rectangle(card, (left, top), (CARD_W - right - 1, CARD_H - bottom - 1), (30, 30, 30), 2)
    return card


def make_photo(card: np.ndarray, angle=4.0, size=(900, 1200), bg=55) -> np.ndarray:
    """Place a card on a dark, slightly noisy table, rotated by `angle` degrees."""
    w, h = size
    rng = np.random.default_rng(1)
    photo = np.clip(rng.normal(bg, 6, (h, w, 3)), 0, 255).astype(np.uint8)
    ch, cw = card.shape[:2]
    m = cv2.getRotationMatrix2D((cw / 2, ch / 2), angle, 1.0)
    m[0, 2] += (w - cw) / 2
    m[1, 2] += (h - ch) / 2
    mask = cv2.warpAffine(np.full((ch, cw), 255, np.uint8), m, (w, h))
    warped = cv2.warpAffine(card, m, (w, h))
    photo[mask > 0] = warped[mask > 0]
    return photo


def to_jpeg(image: np.ndarray, exif_orientation: int = None) -> bytes:
    pil = Image.fromarray(image)
    buf = io.BytesIO()
    if exif_orientation:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation
        pil.save(buf, format="JPEG", quality=92, exif=exif)
    else:
        pil.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def make_slab(card: np.ndarray, seed=0) -> np.ndarray:
    """A PSA-style slab: clear plastic holder (3.25 x 5.375 in) with a label above the card."""
    ch, cw = card.shape[:2]
    sw = int(cw * 3.25 / 2.5)
    sh = int(sw * 5.375 / 3.25)
    slab = np.full((sh, sw, 3), 205, np.uint8)  # frosted plastic
    label_h = int(sh * 0.17)
    cv2.rectangle(slab, (12, 12), (sw - 13, label_h), (240, 240, 240), -1)  # label
    cv2.rectangle(slab, (24, 24), (sw - 25, 24 + label_h // 4), (40, 40, 200), -1)  # red band
    cv2.putText(slab, "2021 TEST CARD  GEM MT 10", (30, label_h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (20, 20, 20), 2)
    x0 = (sw - cw) // 2
    y0 = label_h + (sh - label_h - ch) // 2
    cv2.rectangle(slab, (x0 - 6, y0 - 6), (x0 + cw + 5, y0 + ch + 5), (170, 170, 170), 2)  # inner well
    slab[y0:y0 + ch, x0:x0 + cw] = card
    cv2.rectangle(slab, (0, 0), (sw - 1, sh - 1), (150, 150, 150), 3)  # holder edge
    return slab
