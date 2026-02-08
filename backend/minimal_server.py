"""
Minimal test server - just the mock endpoint, no heavy dependencies
"""
from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

app = FastAPI(title="SlabMeUp Minimal")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/batch-analyze-mock-simple")
async def mock_simple():
    return {
        "success": True,
        "detected": True,
        "detection": {
            "card_region": [100, 100, 400, 600],
            "confidence": 0.95
        },
        "psa_grade": {
            "grade": 7,
            "grade_label": "NM",
            "description": "Near Mint - Shows slight wear"
        },
        "confidence": 0.92,
        "overall_score": 0.88,
        "quality_score": 0.88
    }

@app.post("/api/fast-detect-card")
async def fast_detect_card(file: UploadFile = File(None)):
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        if file:
            contents = await file.read()
            logger.info(f"Received file: {file.filename}, size: {len(contents)} bytes")
        
        return {
            "success": True,
            "detected": True,
            "detection": {
                "card_region": [100, 100, 400, 600],
                "confidence": 0.95
            },
            "psa_grade": {
                "grade": 7,
                "grade_label": "NM",
                "description": "Near Mint"
            },
            "confidence": 0.92,
            "overall_score": 0.88,
            "quality_score": 0.88
        }
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        return {"success": False, "error": str(e), "detected": False}

if __name__ == "__main__":
    print("🚀 Starting minimal SlabMeUp server...")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )
