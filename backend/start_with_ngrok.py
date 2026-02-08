#!/usr/bin/env python3
"""
Start backend server with ngrok tunnel
"""
import subprocess
import sys
import os
import time

# Install pyngrok if needed
try:
    from pyngrok import ngrok
except ImportError:
    print("Installing pyngrok...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pyngrok", "-q"])
    from pyngrok import ngrok

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    try:
        # Start the backend server in background
        print("[BACKEND] Starting FastAPI server on localhost:8000...")
        from main import app
        import uvicorn
        
        # Start server in a thread
        server_thread = uvicorn.Server(
            uvicorn.Config(
                app,
                host="0.0.0.0",
                port=8000,
                reload=False,
                log_level="info"
            )
        )
        
        import threading
        thread = threading.Thread(target=lambda: asyncio.run(server_thread.serve()))
        thread.daemon = True
        thread.start()
        
        # Wait for server to start
        time.sleep(3)
        
        # Create ngrok tunnel
        print("[NGROK] Creating public tunnel to http://localhost:8000...")
        public_url = ngrok.connect(8000, "http")
        print(f"\n{'='*60}")
        print(f"✓ BACKEND TUNNEL READY")
        print(f"✓ Public URL: {public_url}")
        print(f"{'='*60}\n")
        print(f"Update frontend to use: {public_url}/api/fast-detect-card")
        print(f"\nPress Ctrl+C to stop\n")
        
        # Keep running
        ngrok_process = ngrok.get_ngrok_process()
        ngrok_process.proc.wait()
        
    except KeyboardInterrupt:
        print("\n[BACKEND] Stopping...")
        ngrok.kill()
        sys.exit(0)
    except Exception as e:
        print(f"[ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
