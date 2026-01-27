"""
SlabMeUp Backend - FastAPI Server
Handles heavy ML/CV operations for card detection and analysis
"""

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import os
from dotenv import load_dotenv
import logging

from services.card_detection import CardDetectionService
from services.scratch_detection import ScratchDetectionService
from services.image_processing import ImageProcessingService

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

# Initialize services
card_detection_service = CardDetectionService()
scratch_detection_service = ScratchDetectionService()
image_processing_service = ImageProcessingService()


@app.get("/health")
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


@app.post("/api/detect-card")
async def detect_card(file: UploadFile = File(...)):
    """
    Detect and localize card in image
    Returns: card boundaries, centered crop, quality assessment
    """
    try:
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
    5. Generate report
    """
    try:
        contents = await file.read()
        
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
        
        # Step 3: Analyze surface
        scratch_result = await scratch_detection_service.detect_scratches(contents)
        
        # Step 4: Generate comprehensive report
        return {
            "success": True,
            "detection": {
                "card_detected": True,
                "confidence": detection_result["confidence"],
                "boundaries": detection_result["boundaries"],
                "tilt_angle": detection_result["tilt_angle"],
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
            "centered_crop": detection_result["centered_crop"],
            "processed_image": preprocess_result["processed"],
        }
    except Exception as e:
        logger.error(f"Batch analysis error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    
    # Run server
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("BACKEND_PORT", 8000)),
        reload=os.getenv("ENVIRONMENT", "development") == "development"
    )
