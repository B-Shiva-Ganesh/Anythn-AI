import os
from pathlib import Path

# Base Paths
BASE_DIR = Path(__file__).resolve().parent
BIN_DIR = BASE_DIR / "bin"
MODELS_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"
LOGS_DIR = BASE_DIR / "logs"

# Ensure runtime directories exist
for folder in [BIN_DIR, MODELS_DIR, DATA_DIR, STATIC_DIR, LOGS_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

# LLM Server Configuration - Uncensored Dolphin 3.0 Primary Model
LLAMA_SERVER_BIN = BIN_DIR / "llama-server.exe"
DEFAULT_MODEL_NAME = "dolphin3.0-qwen2.5-3b-q4_k_m.gguf"
DEFAULT_MODEL_PATH = MODELS_DIR / DEFAULT_MODEL_NAME
LLM_HOST = "127.0.0.1"
LLM_PORT = 8080
LLM_URL = f"http://{LLM_HOST}:{LLM_PORT}"
LLM_CTX_SIZE = 8192
LLM_THREADS = 8  # Matched to Ryzen 7 5800HS 8 physical cores

# Web Interface Configuration
WEB_HOST = "127.0.0.1"
WEB_PORT = 8000
WEB_URL = f"http://{WEB_HOST}:{WEB_PORT}"

# Database Configuration
DB_PATH = DATA_DIR / "agent_memory.db"

# Safety & Permissions
AUTO_APPROVE_READ_ONLY = True
REQUIRE_CONFIRMATION_FOR_DESTRUCTIVE = True
APPROVAL_TIMEOUT_SECONDS = 300
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_SCRAPED_CHARS = 25000
BROWSER_TIMEOUT_MS = 15000
