#!/usr/bin/env python
"""
Start FastAPI backend with ngrok tunnel for mobile access
"""
import subprocess
import time
from pyngrok import ngrok
import sys

# Start uvicorn server
print("Starting backend server on port 8000...")
server_process = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE
)

# Wait for server to start
time.sleep(3)

# Start ngrok tunnel
print("Starting ngrok tunnel...")
try:
    public_url = ngrok.connect(8000, "http")
    print(f"\n{'='*60}")
    print(f"✅ Backend tunnel ready!")
    print(f"PUBLIC URL: {public_url}")
    print(f"{'='*60}\n")
    
    # Keep the tunnel alive
    ngrok_process = ngrok.get_ngrok_process()
    ngrok_process.proc.wait()
except KeyboardInterrupt:
    print("\nShutting down...")
    ngrok.kill()
    server_process.terminate()
except Exception as e:
    print(f"Error: {e}")
    ngrok.kill()
    server_process.terminate()
