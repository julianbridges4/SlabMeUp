#!/usr/bin/env python3
"""
Simple server runner that ensures proper imports
"""
import sys
import os

# Add current directory to path so services can be imported
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    try:
        import uvicorn
        from main import app
        
        print("[SERVER] Starting FastAPI server...")
        
        uvicorn.run(
            app,
            host="0.0.0.0",
            port=8000,
            reload=False,
            log_level="info"
        )
    except Exception as e:
        print(f"[SERVER ERROR] {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
