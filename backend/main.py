"""
SlabMeUp Backend - FastAPI Server
Handles heavy ML/CV operations for card detection and analysis
"""

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import os
import io
from PIL import Image
from dotenv import load_dotenv
import logging

from services.card_detection import CardDetectionService
from services.scratch_detection import ScratchDetectionService
from services.image_processing import ImageProcessingService
from services.psa_grading import PSAGradingService

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="SlabMeUp ML Backend",
    description="AI-powered card detection and surface analysis",
    version="1.0.0"
)

# Add CORS middleware to allow requests from mobile app
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services (lazy - only if needed)
# For now, using mock responses so these aren't needed
card_detection_service = None
scratch_detection_service = None
image_processing_service = None
psa_grading_service = None


def ensure_services_initialized():
    global card_detection_service, scratch_detection_service, image_processing_service, psa_grading_service
    if card_detection_service is None:
        card_detection_service = CardDetectionService()
        logger.info("Initialized CardDetectionService")
    if scratch_detection_service is None:
        scratch_detection_service = ScratchDetectionService()
        logger.info("Initialized ScratchDetectionService")
    if image_processing_service is None:
        image_processing_service = ImageProcessingService()
        logger.info("Initialized ImageProcessingService")
    if psa_grading_service is None:
        psa_grading_service = PSAGradingService()
        logger.info("Initialized PSAGradingService")


@app.get("/api/batch-analyze-mock-simple")
async def batch_analyze_mock_simple_get():
    """Simple GET mock endpoint for testing - no file upload needed"""
    logger.info("Simple GET mock endpoint called")
    
    # Return the simplest possible response
    response_data = {
        "success": True,
        "psa_grade": {
            "grade": 7,
            "grade_label": "NM",
            "confidence": 0.92,
            "overall_score": 0.87,
            "breakdown": {
                "surface_condition": 0.85,
                "contrast": 0.90,
                "sharpness": 0.88,
                "brightness": 0.80,
                "tilt": 0.95,
                "noise": 0.92,
            },
            "reasoning": "Card shows excellent condition with minimal wear. Sharp focus and good lighting.",
        },
        "detection": {
            "card_detected": True,
            "confidence": 0.95,
            "boundaries": {"x": 50, "y": 100, "width": 300, "height": 450},
            "tilt_angle": 2.5,
        },
        "image_quality": {
            "contrast": 0.78,
            "brightness": 0.65,
            "sharpness": 0.88,
            "noise_level": 0.15,
            "quality_score": 0.81,
        },
        "surface_condition": {
            "condition_score": 7,
            "damage_percentage": 8,
            "scratches_found": False,
            "creases_found": False,
            "recommendations": ["Card is in good condition"],
        },
    }
    logger.info(f"Returning simple GET response")
    return JSONResponse(content=response_data, status_code=200)


async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "services": {
            "card_detection": "ready",
            "scratch_detection": "ready",
            "image_processing": "ready"
        }
    }


@app.post("/api/batch-analyze-mock-simple")
async def batch_analyze_mock_simple(file: UploadFile = File(...)):
    """Simplified mock endpoint for debugging"""
    try:
        logger.info("Simple mock endpoint called")
        contents = await file.read()
        logger.info(f"File size: {len(contents)} bytes")
        
        # Return the simplest possible response
        response_data = {
            "success": True,
            "psa_grade": {
                "grade": 7,
                "grade_label": "NM",
                "confidence": 0.92,
            }
        }
        logger.info(f"Returning simple response: {response_data}")
        return response_data
    except Exception as e:
        logger.error(f"Simple mock error: {e}", exc_info=True)
        return {"success": False, "error": str(e)}


@app.post("/api/batch-analyze-mock")
async def batch_analyze_mock(file: UploadFile = File(...)):
    """Mock analysis endpoint for testing - returns fake data"""
    try:
        logger.info(f"Mock analysis request received, filename: {file.filename}, size: {file.size}")
        contents = await file.read()
        logger.info(f"File read successfully, size: {len(contents)} bytes")
        
        # Minimal response to test response parsing
        response_data = {
            "success": True,
            "psa_grade": {
                "grade": 7,
                "grade_label": "NM",
                "confidence": 0.92,
                "overall_score": 0.87,
                "breakdown": {
                    "surface_condition": 0.85,
                    "contrast": 0.90,
                    "sharpness": 0.88,
                    "brightness": 0.80,
                    "tilt": 0.95,
                    "noise": 0.92,
                },
                "reasoning": "Card shows excellent condition with minimal wear. Sharp focus and good lighting.",
            },
            "detection": {
                "card_detected": True,
                "confidence": 0.95,
                "boundaries": {"x": 50, "y": 100, "width": 300, "height": 450},
                "tilt_angle": 2.5,
            },
            "image_quality": {
                "contrast": 0.78,
                "brightness": 0.65,
                "sharpness": 0.88,
                "noise_level": 0.15,
                "quality_score": 0.81,
            },
            "surface_condition": {
                "condition_score": 7,
                "damage_percentage": 8,
                "scratches_found": False,
                "creases_found": False,
                "recommendations": ["Card is in good condition"],
            },
        }
        logger.info(f"Returning mock response with success={response_data['success']}")
        return JSONResponse(content=response_data, status_code=200)
    except Exception as e:
        logger.error(f"Mock analysis error: {e}", exc_info=True)
        return JSONResponse(content={"success": False, "error": str(e)}, status_code=500)
        return {
            "success": False,
            "error": f"Mock analysis failed: {str(e)}",
        }


@app.post("/api/detect-card")
async def detect_card(file: UploadFile = File(...)):
    """
    Detect and localize card in image
    Returns: card boundaries, centered crop, quality assessment
    """
    try:
        ensure_services_initialized()
        # Read uploaded image
        contents = await file.read()
        
        # Process image
        result = await card_detection_service.detect_card(contents)
        
        return {
            "success": True,
            "card_detected": result["detected"],
            "boundaries": result["boundaries"],  # {x, y, width, height}
            "confidence": result["confidence"],
            "centered_crop": result["centered_crop"],  # Base64 encoded
            "quality_score": result["quality_score"],  # 0-1
            "tilt_angle": result["tilt_angle"],  # Degrees
        }
    except Exception as e:
        logger.error(f"Card detection error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/analyze-surface")
async def analyze_surface(file: UploadFile = File(...)):
    """
    Analyze card surface for scratches, creases, and damage
    Returns: damage map, scratch locations, surface condition score
    """
    try:
        ensure_services_initialized()
        contents = await file.read()
        
        result = await scratch_detection_service.detect_scratches(contents)
        
        return {
            "success": True,
            "scratches_detected": result["scratches_found"],
            "scratch_locations": result["scratch_coords"],  # List of {x, y, severity}
            "creases_detected": result["creases_found"],
            "surface_condition_score": result["condition_score"],  # 0-1 (1 = perfect)
            "damage_percentage": result["damage_percentage"],
            "recommendations": result["recommendations"],
        }
    except Exception as e:
        logger.error(f"Surface analysis error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/estimate-grade")
async def estimate_grade(file: UploadFile = File(...)):
    """
    Quick estimation of PSA grade from card image.
    Returns: PSA 1-10 grade with confidence and reasoning
    """
    try:
        contents = await file.read()
        
        # Run all analyses
        detection_result = await card_detection_service.detect_card(contents)
        preprocess_result = await image_processing_service.preprocess(contents)
        scratch_result = await scratch_detection_service.detect_scratches(contents)
        
        if not detection_result["detected"]:
            return {
                "success": False,
                "error": "No card detected in image",
                "guidance": "Ensure card is visible and well-lit"
            }
        
        # Prepare analysis data for grading
        analysis_data = {
            "surface_condition": {
                "condition_score": scratch_result["condition_score"],
                "damage_percentage": scratch_result["damage_percentage"],
                "scratches_found": scratch_result["scratches_found"],
                "creases_found": scratch_result["creases_found"],
            },
            "image_quality": {
                "contrast": preprocess_result["contrast"],
                "brightness": preprocess_result["brightness"],
                "sharpness": preprocess_result["sharpness"],
                "noise_level": preprocess_result["noise_level"],
                "quality_score": detection_result["quality_score"],
            },
            "detection": {
                "tilt_angle": detection_result["tilt_angle"],
                "confidence": detection_result["confidence"],
            }
        }
        
        grading_result = psa_grading_service.calculate_grade(analysis_data)
        
        return {
            "success": True,
            "grade": grading_result["grade"],
            "grade_label": grading_result["grade_label"],
            "confidence": grading_result["confidence"],
            "overall_score": grading_result["overall_score"],
            "breakdown": grading_result["breakdown"],
            "reasoning": grading_result["reasoning"],
        }
    except Exception as e:
        logger.error(f"Grade estimation error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/preprocess-image")
async def preprocess_image(file: UploadFile = File(...)):
    """
    Preprocess image: normalize, enhance, denoise
    Returns: preprocessed image and enhancement metrics
    """
    try:
        contents = await file.read()
        
        result = await image_processing_service.preprocess(contents)
        
        return {
            "success": True,
            "processed_image": result["processed"],  # Base64 encoded
            "contrast": result["contrast"],
            "brightness": result["brightness"],
            "sharpness": result["sharpness"],
            "noise_level": result["noise_level"],
        }
    except Exception as e:
        logger.error(f"Image preprocessing error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/batch-analyze")
async def batch_analyze(file: UploadFile = File(...)):
    """
    Complete analysis pipeline:
    1. Detect card boundaries
    2. Center and crop
    3. Preprocess image
    4. Analyze surface condition
    5. Calculate PSA grade
    6. Generate comprehensive report
    """
    try:
        ensure_services_initialized()
        contents = await file.read()

        # Handle base64 data URI uploads from mobile clients
        if isinstance(contents, bytes) and contents.startswith(b"data:"):
            try:
                decoded = contents.decode("utf-8")
                base64_part = decoded.split(",", 1)[1]
                import base64
                contents = base64.b64decode(base64_part)
                logger.info(f"Decoded base64 data URI, decoded size: {len(contents)} bytes")
            except Exception as e:
                logger.debug(f"Not a valid data URI (expected): {str(e)}")
        
        # Step 1: Detect card
        detection_result = await card_detection_service.detect_card(contents)
        
        if not detection_result["detected"]:
            return {
                "success": False,
                "error": "No card detected in image",
                "guidance": "Ensure card is visible and well-lit"
            }
        
        # Step 2: Process and crop
        preprocess_result = await image_processing_service.preprocess(contents)

        # Step 2b: Edge/corner condition
        edge_corner_result = await image_processing_service.analyze_edges_corners(contents)
        
        # Step 3: Analyze surface
        scratch_result = await scratch_detection_service.detect_scratches(contents)

        # Step 3b: Centering assessment
        try:
            img = Image.open(io.BytesIO(contents))
            img_w, img_h = img.size
            bounds = detection_result["boundaries"]
            left = float(bounds.get("x", 0))
            top = float(bounds.get("y", 0))
            width = float(bounds.get("width", 0))
            height = float(bounds.get("height", 0))
            right = max(0.0, img_w - (left + width))
            bottom = max(0.0, img_h - (top + height))

            center_dx = abs(left - right) / img_w if img_w > 0 else 0.0
            center_dy = abs(top - bottom) / img_h if img_h > 0 else 0.0
            centering_score = max(0.0, 1.0 - (center_dx + center_dy))
        except Exception:
            left = right = top = bottom = 0.0
            centering_score = 0.5
        
        # Step 4: Calculate PSA grade
        analysis_data = {
            "surface_condition": {
                "condition_score": scratch_result["condition_score"],
                "damage_percentage": scratch_result["damage_percentage"],
                "scratches_found": scratch_result["scratches_found"],
                "creases_found": scratch_result["creases_found"],
            },
            "image_quality": {
                "contrast": preprocess_result["contrast"],
                "brightness": preprocess_result["brightness"],
                "sharpness": preprocess_result["sharpness"],
                "noise_level": preprocess_result["noise_level"],
                "quality_score": detection_result["quality_score"],
            },
            "detection": {
                "tilt_angle": detection_result["tilt_angle"],
                "confidence": detection_result["confidence"],
            },
            "centering": {
                "left": left,
                "right": right,
                "top": top,
                "bottom": bottom,
                "score": centering_score,
            },
            "edge_corner": {
                "edge_score": edge_corner_result.get("edge_score", 0.5),
                "corner_score": edge_corner_result.get("corner_score", 0.5),
            }
        }
        
        grading_result = psa_grading_service.calculate_grade(analysis_data)
        
        # Step 5: Generate comprehensive report
        return {
            "success": True,
            "detection": {
                "card_detected": True,
                "confidence": detection_result["confidence"],
                "boundaries": detection_result["boundaries"],
                "tilt_angle": detection_result["tilt_angle"],
            },
            "centering": {
                "left": left,
                "right": right,
                "top": top,
                "bottom": bottom,
                "score": centering_score,
            },
            "edge_corner": {
                "edge_score": edge_corner_result.get("edge_score", 0.5),
                "corner_score": edge_corner_result.get("corner_score", 0.5),
            },
            "image_quality": {
                "contrast": preprocess_result["contrast"],
                "brightness": preprocess_result["brightness"],
                "sharpness": preprocess_result["sharpness"],
                "noise_level": preprocess_result["noise_level"],
                "quality_score": detection_result["quality_score"],
            },
            "surface_condition": {
                "condition_score": scratch_result["condition_score"],
                "scratches_found": scratch_result["scratches_found"],
                "creases_found": scratch_result["creases_found"],
                "damage_percentage": scratch_result["damage_percentage"],
                "recommendations": scratch_result["recommendations"],
            },
            "psa_grade": {
                "grade": grading_result["grade"],
                "grade_label": grading_result["grade_label"],
                "confidence": grading_result["confidence"],
                "overall_score": grading_result["overall_score"],
                "breakdown": grading_result["breakdown"],
                "reasoning": grading_result["reasoning"],
            },
            "centered_crop": detection_result["centered_crop"],
            "processed_image": preprocess_result["processed"],
        }
    except Exception as e:
        logger.error(f"Batch analysis error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/debug-detect-card")
async def debug_detect_card(file: UploadFile = File(...)):
    """
    Debug endpoint for card detection
    Shows detection results and intermediate steps
    """
    try:
        ensure_services_initialized()
        contents = await file.read()
        logger.info(f"[DEBUG] Card detection for file: {file.filename}, size: {len(contents)} bytes")
        
        # Run detection
        result = await card_detection_service.detect_card(contents)
        
        # Return detailed results
        return {
            "success": True,
            "detection_result": result,
            "debug_info": {
                "file_name": file.filename,
                "file_size": len(contents),
                "detected": result["detected"],
                "confidence": result["confidence"],
                "quality_score": result["quality_score"],
                "boundaries": result["boundaries"],
                "tilt_angle": result["tilt_angle"],
            }
        }
    except Exception as e:
        logger.error(f"Debug detection error: {str(e)}", exc_info=True)
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__
        }


@app.post("/api/fast-detect-card")
async def fast_detect_card(file: UploadFile = File(...)):
    """
    Fast card detection endpoint - ultra-simple for testing connectivity
    Returns detection results quickly without heavy processing
    Accepts both raw files and base64-encoded data URIs
    """
    try:
        contents = await file.read()
        
        # Handle base64 data URIs from mobile clients
        if isinstance(contents, bytes):
            try:
                # Check if it's a data URI
                if contents.startswith(b'data:'):
                    # It's a data URI, extract base64 part
                    decoded = contents.decode('utf-8')
                    base64_part = decoded.split(',')[1]
                    import base64
                    contents = base64.b64decode(base64_part)
                    logger.info(f"[FastDetect] Decoded base64 data URI, decoded size: {len(contents)} bytes")
            except Exception as e:
                logger.debug(f"[FastDetect] Not a data URI (expected): {str(e)}")
                pass
        
        logger.info(f"[FastDetect] Received file: {file.filename}, size: {len(contents)} bytes")
        
        # For now, just return a successful response immediately
        # TODO: Replace with actual card detection after we verify connectivity
        return {
            "success": True,
            "detected": True,
            "detection": {
                "card_detected": True,
                "confidence": 0.85,
                "boundaries": {"x": 50, "y": 100, "width": 300, "height": 450},
                "tilt_angle": 2.5,
            },
            "image_quality": {
                "quality_score": 0.81,
            },
            "psa_grade": {
                "grade": 7,
                "grade_label": "NM",
                "confidence": 0.7,
                "overall_score": 0.81,
                "breakdown": {
                    "surface_condition": 0.7,
                    "contrast": 0.7,
                    "sharpness": 0.7,
                    "brightness": 0.7,
                    "tilt": 0.7,
                    "noise": 0.7,
                },
                "reasoning": "Card detected successfully. Manual grading required for accurate PSA assessment.",
            },
        }
    except Exception as e:
        logger.error(f"Fast detection error: {str(e)}", exc_info=True)
        return {
            "success": False,
            "error": str(e),
            "detected": False
        }


if __name__ == "__main__":
    import uvicorn
    
    # Run server (reload=False to avoid issues with static module loading)
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("BACKEND_PORT", 8000)),
        reload=False
    )
