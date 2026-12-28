"""
Vision grading: Claude judges surface, edges and corners from the card crop.

Used by the hybrid grader. Centering stays with the OpenCV measurement, which
is precise; the OpenCV surface/edge/corner checks are not (see README), so in
hybrid mode those three sub-scores come from here instead.

Credentials come from the environment like any Anthropic SDK client:
ANTHROPIC_API_KEY (backend/.env works), or an `ant auth login` profile.
A failed call never fails the analysis: assess() returns ok=False with the
reason, and the caller falls back to the OpenCV scores.
"""

import base64
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import anthropic
import cv2
import numpy as np
import pydantic
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-opus-5-6"
MAX_SIDE = 1568  # larger images are downscaled by the API anyway
CORNER_FRACTION = 0.18  # each corner close-up covers this share of the card width
CORNER_TILE = 400  # px per corner in the close-up sheet

# The response's check names, mapped to the grading breakdown's keys
CHECKS = {"surface": "surface_condition", "edges": "edge", "corners": "corner"}

SYSTEM_PROMPT = """You grade trading cards the way PSA does, from photos.

You are shown a photo of one card, already cropped to the card and straightened, \
followed by a sheet of close-ups of its four corners (top-left, top-right, \
bottom-left, bottom-right). Judge three things, each on its own:

- surface: scratches, print lines, scuffs, dents, creases, stains, loss of gloss
- edges: chipping, whitening, roughness, nicks along the four edges
- corners: rounding, softness, whitening, fraying, dings

Do not judge centering; it is measured separately.

For each, give the highest PSA grade (1-10) that the card could receive if that \
were the only thing wrong with it, using PSA's published standards: a 10 shows \
no visible flaw under close inspection, a 9 allows one minor flaw, an 8 slight \
wear, a 7 light wear visible on inspection, and so on down. Be as strict as PSA \
would be; most raw cards are not 10s.

If the photo does not let you judge one of them (glare over the area, blur, the \
area cut off, too low resolution), set assessable to false for it rather than \
guessing, and say why. Scratches or scuffs on a plastic holder are not damage \
to the card. Keep every reason to one short sentence a collector would \
understand, naming where on the card the problem is."""


class CheckAssessment(BaseModel):
    assessable: bool = Field(description="False if the photo does not show this well enough to judge")
    grade: int = Field(ge=1, le=10, description="Highest PSA grade this aspect alone allows")
    reason: str = Field(description="One short sentence: what you saw and where")


class VisionAssessment(BaseModel):
    surface: CheckAssessment
    edges: CheckAssessment
    corners: CheckAssessment
    summary: str = Field(description="One or two sentences on the card's overall condition")


@dataclass
class VisionResult:
    ok: bool
    scores: Dict[str, Optional[float]] = field(default_factory=dict)  # breakdown key -> 0-1 or None
    notes: Dict[str, str] = field(default_factory=dict)  # breakdown key -> reason
    summary: str = ""
    error: str = ""
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0


def grade_to_score(grade: int) -> float:
    """PSA grade -> 0-1 sub-score; the inverse of PSAGradingService._score_to_grade."""
    return (grade - 1) / 9


def encode_jpeg(image: np.ndarray, max_side: int = MAX_SIDE) -> str:
    h, w = image.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    if scale < 1:
        image = cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(image, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise ValueError("could not encode image")
    return base64.standard_b64encode(buf.tobytes()).decode("ascii")


def corner_sheet(crop: np.ndarray) -> np.ndarray:
    """2x2 sheet of the card's corners at full resolution: TL, TR / BL, BR."""
    h, w = crop.shape[:2]
    s = max(8, int(w * CORNER_FRACTION))
    tiles = [crop[:s, :s], crop[:s, w - s:], crop[h - s:, :s], crop[h - s:, w - s:]]
    tiles = [cv2.resize(t, (CORNER_TILE, CORNER_TILE), interpolation=cv2.INTER_CUBIC) for t in tiles]
    gap = np.full((CORNER_TILE, 6, 3), 255, np.uint8)
    rows = [np.hstack([tiles[0], gap, tiles[1]]), np.hstack([tiles[2], gap, tiles[3]])]
    return np.vstack([rows[0], np.full((6, rows[0].shape[1], 3), 255, np.uint8), rows[1]])


def to_result(assessment: VisionAssessment) -> Dict[str, Any]:
    scores, notes = {}, {}
    for name, key in CHECKS.items():
        check: CheckAssessment = getattr(assessment, name)
        scores[key] = grade_to_score(check.grade) if check.assessable else None
        notes[key] = check.reason.strip()
    return {"scores": scores, "notes": notes, "summary": assessment.summary.strip()}


class VisionGradingService:
    def __init__(self, client: Optional[Any] = None, model: Optional[str] = None):
        self._client = client  # created on first use, so a missing key only matters in hybrid mode
        self.model = model or os.getenv("SLABMEUP_VISION_MODEL", DEFAULT_MODEL)
        # Running totals since start-up, for cost reporting (eval/run_eval.py reads them)
        self.totals = {"calls": 0, "failed": 0, "input_tokens": 0, "output_tokens": 0}

    @property
    def client(self):
        if self._client is None:
            self._client = anthropic.AsyncAnthropic(timeout=120.0)
        return self._client

    async def assess(self, crop: np.ndarray, in_slab: bool = False) -> VisionResult:
        """crop: the deskewed card, RGB. in_slab: the photo shows the card in a PSA holder."""
        result = await self._assess(crop, in_slab)
        self.totals["calls"] += 1
        self.totals["failed"] += 0 if result.ok else 1
        self.totals["input_tokens"] += result.input_tokens
        self.totals["output_tokens"] += result.output_tokens
        return result

    async def _assess(self, crop: np.ndarray, in_slab: bool) -> VisionResult:
        result = VisionResult(ok=False, model=self.model)
        try:
            images = [encode_jpeg(crop), encode_jpeg(corner_sheet(crop))]
        except (ValueError, cv2.error) as e:
            result.error = f"could not prepare the image: {e}"
            return result

        where = "It was photographed inside a PSA plastic holder." if in_slab else "It was photographed raw."
        content = [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": images[0]}},
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": images[1]}},
            {"type": "text", "text": f"The card, then its four corners. {where} Grade surface, edges and corners."},
        ]
        try:
            response = await self.client.beta.messages.parse(
                model=self.model,
                max_tokens=16000,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": content}],
                output_config={"effort": "medium"},
                output_format=VisionAssessment,
                # On a safety decline, the API retries on a fallback model in the same call
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except pydantic.ValidationError as e:
            result.error = f"the answer did not match the expected format ({e.error_count()} problem(s))"
            return result
        except anthropic.AuthenticationError:
            result.error = "no valid Anthropic credentials (set ANTHROPIC_API_KEY in backend/.env)"
            return result
        except anthropic.RateLimitError:
            result.error = "rate limited by the Anthropic API"
            return result
        except anthropic.APIStatusError as e:
            result.error = f"Anthropic API error {e.status_code}: {e.message}"
            return result
        except anthropic.APIConnectionError:
            result.error = "could not reach the Anthropic API"
            return result
        # No credentials at all: the SDK raises TypeError; a broken `ant` profile: CredentialsError
        except (anthropic.CredentialsError, TypeError):
            result.error = "no Anthropic credentials (set ANTHROPIC_API_KEY in backend/.env, or run ant auth login)"
            return result

        usage = getattr(response, "usage", None)
        result.input_tokens = getattr(usage, "input_tokens", 0) or 0
        result.output_tokens = getattr(usage, "output_tokens", 0) or 0
        result.model = getattr(response, "model", self.model) or self.model
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            result.error = f"no usable answer (stop reason: {response.stop_reason})"
            return result

        parsed = to_result(response.parsed_output)
        result.ok = True
        result.scores, result.notes, result.summary = parsed["scores"], parsed["notes"], parsed["summary"]
        return result
