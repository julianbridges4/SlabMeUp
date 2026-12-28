"""
SlabMeUp Backend - FastAPI Server
Card detection, surface/centering/edge analysis and PSA-style grading.

The app calls /api/batch-analyze; its response shape is defined in schemas.py.
"""

import base64
import io
import logging
import os
import secrets
from typing import Any, Dict, Optional, Union

import cv2
import numpy as np
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from PIL import Image, ImageOps, UnidentifiedImageError

from schemas import AnalysisFailure, BatchAnalyzeResponse
from services.card_detection import CardDetectionService
from services.image_processing import ImageProcessingService
from services.psa_grading import PSAGradingService
from services.scratch_detection import ScratchDetectionService
from services.vision_grading import VisionGradingService

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Settings (environment variables; see .env.example). The defaults suit running
# on your own PC; a hosted backend should set all of these.
# ---------------------------------------------------------------------------

PRODUCTION = os.getenv("ENVIRONMENT", "development").strip().lower() == "production"
# When set, every /api/ request needs the header `X-API-Key: <this value>`.
API_KEY = os.getenv("SLABMEUP_API_KEY", "").strip()
# Comma-separated origins allowed to call the API from a browser (the web app). "*" = any.
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
MAX_UPLOAD_BYTES = int(float(os.getenv("MAX_UPLOAD_MB", "15")) * 1024 * 1024)

if PRODUCTION and not API_KEY:
    logging.getLogger(__name__).warning(
        "ENVIRONMENT=production but SLABMEUP_API_KEY is not set: anyone with the URL can use the API"
    )

app = FastAPI(
    title="SlabMeUp ML Backend",
    description="Card detection, surface analysis and PSA-style grading",
    version="1.1.0",
    # The interactive docs are handy locally; a public server needn't advertise its API
    docs_url=None if PRODUCTION else "/docs",
    redoc_url=None if PRODUCTION else "/redoc",
    openapi_url=None if PRODUCTION else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,  # the app sends no cookies
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.middleware("http")
async def guard_api(request: Request, call_next):
    """Require the API key and cap the upload size on /api/ routes; /health stays open."""
    if request.url.path.startswith("/api/") and request.method != "OPTIONS":
        if API_KEY and not secrets.compare_digest(request.headers.get("x-api-key", ""), API_KEY):
            return JSONResponse(status_code=401, content={"detail": "Missing or wrong API key"})
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_UPLOAD_BYTES:
            return JSONResponse(
                status_code=413,
                content={"detail": f"Upload is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB"},
            )
    return await call_next(request)

card_detection_service = CardDetectionService()
scratch_detection_service = ScratchDetectionService()
image_processing_service = ImageProcessingService()
psa_grading_service = PSAGradingService()
vision_grading_service = VisionGradingService()

# "opencv": the built-in checks grade everything. "hybrid": OpenCV measures centering
# and Claude judges surface, edges and corners (needs Anthropic credentials, costs per scan).
GRADERS = ("opencv", "hybrid")
DEFAULT_GRADER = os.getenv("SLABMEUP_GRADER", "opencv").strip().lower()
if DEFAULT_GRADER not in GRADERS:
    logger.warning(f"SLABMEUP_GRADER={DEFAULT_GRADER!r} is not one of {GRADERS}; using opencv")
    DEFAULT_GRADER = "opencv"

NO_CARD_GUIDANCE = "Ensure the card is fully visible, centered and well-lit."


# ---------------------------------------------------------------------------
# Image helpers
# ---------------------------------------------------------------------------

def decode_upload(contents: bytes) -> bytes:
    """The native app uploads a base64 data URI; the web app uploads raw bytes."""
    if contents.startswith(b"data:"):
        try:
            return base64.b64decode(contents.split(b",", 1)[1])
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid data URI: {e}")
    return contents


def normalize_image(contents: bytes) -> bytes:
    """
    Decode an upload into upright RGB PNG bytes.
    Phone photos often store rotation in EXIF instead of in the pixels.
    """
    try:
        image = Image.open(io.BytesIO(decode_upload(contents)))
        image = ImageOps.exif_transpose(image).convert("RGB")
    except UnidentifiedImageError:
        raise HTTPException(status_code=400, detail="Upload is not a readable image")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def array_to_png(image: np.ndarray) -> bytes:
    ok, encoded = cv2.imencode(".png", cv2.cvtColor(image, cv2.COLOR_RGB2BGR))
    if not ok:
        raise RuntimeError("Could not encode card crop")
    return encoded.tobytes()


def public_detection(result: Dict[str, Any]) -> Dict[str, Any]:
    """Detection result without internal fields (the raw crop array)."""
    return {k: v for k, v in result.items() if k != "crop_image"}


# ---------------------------------------------------------------------------
# Full pipeline
# ---------------------------------------------------------------------------

async def run_analysis(
    contents: bytes, grader: Optional[str] = None
) -> Union[BatchAnalyzeResponse, AnalysisFailure]:
    """
    1. Detect the card in the photo and deskew it into a portrait crop
    2. Run every condition check on that crop (not the whole photo)
    3. With the hybrid grader, have Claude judge surface, edges and corners
    4. Combine into a PSA-style grade

    grader: "opencv" or "hybrid"; defaults to SLABMEUP_GRADER.
    """
    grader = grader or DEFAULT_GRADER
    if grader not in GRADERS:
        raise ValueError(f"unknown grader {grader!r}")
    image_bytes = normalize_image(contents)

    detection = await card_detection_service.detect_card(image_bytes)
    if not detection["detected"]:
        return AnalysisFailure(error="No card detected in image", guidance=NO_CARD_GUIDANCE)

    crop = detection["crop_image"]
    crop_bytes = array_to_png(crop)
    crop_h, crop_w = crop.shape[:2]

    preprocess = await image_processing_service.preprocess(crop_bytes)
    edge_corner = await image_processing_service.analyze_edges_corners(crop_bytes)
    surface = await scratch_detection_service.detect_scratches(crop_bytes)
    centering = await image_processing_service.analyze_card_centering(
        crop_bytes, {"x": 0, "y": 0, "width": crop_w, "height": crop_h}
    )

    image_quality = {
        "contrast": preprocess["contrast"],
        "brightness": preprocess["brightness"],
        "sharpness": preprocess["sharpness"],
        "noise_level": preprocess["noise_level"],
        "quality_score": detection["quality_score"],
    }

    vision = None
    if grader == "hybrid":
        vision = await vision_grading_service.assess(crop, in_slab=detection.get("method") == "slab")
        if not vision.ok:
            logger.warning(f"[Grading] vision grading failed, using OpenCV: {vision.error}")

    grade = psa_grading_service.calculate_grade({
        "surface_condition": surface,
        "image_quality": image_quality,
        "detection": detection,
        "centering": centering,
        "edge_corner": edge_corner,
    }, vision=vision)

    return BatchAnalyzeResponse(
        analysis_size={"width": crop_w, "height": crop_h},
        detection={
            "card_detected": True,
            "confidence": detection["confidence"],
            "boundaries": detection["boundaries"],
            "tilt_angle": detection["tilt_angle"],
        },
        centering=centering,
        edge_corner=edge_corner,
        image_quality=image_quality,
        surface_condition={
            "condition_score": surface["condition_score"],
            "scratches_found": surface["scratches_found"],
            "creases_found": surface["creases_found"],
            "scratch_coords": surface["scratch_coords"],
            "crease_coords": surface["crease_coords"],
            "damage_percentage": surface["damage_percentage"],
            "recommendations": surface["recommendations"],
        },
        psa_grade=grade,
        centered_crop=detection["centered_crop"],
        processed_image=preprocess["processed"],
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.post(
    "/api/batch-analyze",
    response_model=Union[BatchAnalyzeResponse, AnalysisFailure],
)
async def batch_analyze(file: UploadFile = File(...)):
    """Complete analysis: detect, deskew, assess condition, grade. Used by the app."""
    try:
        return await run_analysis(await file.read())
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Batch analysis error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/estimate-grade")
async def estimate_grade(file: UploadFile = File(...)):
    """Only the grade portion of the full analysis."""
    try:
        result = await run_analysis(await file.read())
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Grade estimation error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    if isinstance(result, AnalysisFailure):
        return result
    return {"success": True, **result.psa_grade.model_dump()}


@app.post("/api/detect-card")
async def detect_card(file: UploadFile = File(...)):
    """Card boundaries, deskewed crop (base64) and photo quality."""
    try:
        result = await card_detection_service.detect_card(normalize_image(await file.read()))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Card detection error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    return {
        "success": True,
        "card_detected": result["detected"],
        "boundaries": result["boundaries"],
        "confidence": result["confidence"],
        "centered_crop": result["centered_crop"],
        "quality_score": result["quality_score"],
        "tilt_angle": result["tilt_angle"],
    }


@app.post("/api/analyze-surface")
async def analyze_surface(file: UploadFile = File(...)):
    """Scratches and creases on an image that is already cropped to the card."""
    try:
        result = await scratch_detection_service.detect_scratches(normalize_image(await file.read()))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Surface analysis error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    return {
        "success": True,
        "scratches_detected": result["scratches_found"],
        "scratch_locations": result["scratch_coords"],
        "creases_detected": result["creases_found"],
        "crease_locations": result["crease_coords"],
        "surface_condition_score": result["condition_score"],
        "damage_percentage": result["damage_percentage"],
        "recommendations": result["recommendations"],
    }


@app.post("/api/preprocess-image")
async def preprocess_image(file: UploadFile = File(...)):
    """Enhanced image (base64) and its quality metrics."""
    try:
        result = await image_processing_service.preprocess(normalize_image(await file.read()))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Image preprocessing error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    return {
        "success": True,
        "processed_image": result["processed"],
        "contrast": result["contrast"],
        "brightness": result["brightness"],
        "sharpness": result["sharpness"],
        "noise_level": result["noise_level"],
    }


@app.post("/api/debug-detect-card")
async def debug_detect_card(file: UploadFile = File(...)):
    """Raw detection result, for debugging detection failures."""
    contents = await file.read()
    try:
        result = public_detection(await card_detection_service.detect_card(normalize_image(contents)))
    except Exception as e:
        logger.error(f"Debug detection error: {e}", exc_info=True)
        return {"success": False, "error": str(e), "error_type": type(e).__name__}
    return {
        "success": True,
        "detection_result": result,
        "debug_info": {"file_name": file.filename, "file_size": len(contents)},
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT") or os.getenv("BACKEND_PORT", 8000)), reload=False)
