import os
import sys
import time
import subprocess
import webbrowser
from pathlib import Path

# Add current dir to path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from config import WEB_HOST, WEB_PORT, WEB_URL, LLM_URL, DEFAULT_MODEL_PATH
from agent.llm_client import llm_manager

def main():
    print("=" * 65)
    print("   ANYTIHN AI - ALL-IN-ONE AUTONOMOUS AI AGENT")
    print("   100% Free - Completely Local - Uncensored - Full Tool Access")
    print("=" * 65)

    # 1. Start Local LLM Inference Engine
    print("\n[1/3] Initializing Local Inference Engine (llama.cpp AVX2)...")
    if not DEFAULT_MODEL_PATH.exists():
        print(f"Error: Model not found at {DEFAULT_MODEL_PATH}")
        sys.exit(1)

    success = llm_manager.start_server(DEFAULT_MODEL_PATH, timeout_secs=60)
    if not success:
        print("Warning: LLM Server did not report healthy. Continuing startup...")
    else:
        print(f"[OK] LLM Server active at {LLM_URL}")

    # 2. Launch FastAPI Web Interface
    print("\n[2/3] Starting Unified Web Interface & Tool Controller...")
    import uvicorn
    import server

    # 3. Open Browser
    print(f"\n[3/3] Ready! Access your Agent at: {WEB_URL}")
    print("Press Ctrl+C to stop.\n" + "=" * 65)

    try:
        webbrowser.open(WEB_URL)
    except Exception:
        pass

    try:
        uvicorn.run(server.app, host=WEB_HOST, port=WEB_PORT, log_level="info")
    except KeyboardInterrupt:
        print("\nShutting down AI Agent...")
    finally:
        llm_manager.stop_server()
        print("All processes stopped safely.")

if __name__ == "__main__":
    main()
