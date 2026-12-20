"""
Central configuration for the Ooty Hacks 2026 AI/ML inference service.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

SERVICE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SERVICE_DIR.parent

load_dotenv(PROJECT_ROOT / ".env", override=False)

MODELS_DIR = Path(os.getenv("MODELS_DIR", str(PROJECT_ROOT / "models"))).resolve()
HF_CACHE_DIR = Path(os.getenv("HF_HOME", str(MODELS_DIR / "hf_cache"))).resolve()
os.environ.setdefault("HF_HOME", str(HF_CACHE_DIR))

LOGS_DIR = Path(os.getenv("LOGS_DIR", str(PROJECT_ROOT / "logs"))).resolve()
DATASETS_DIR = Path(os.getenv("DATASETS_DIR", str(PROJECT_ROOT / "datasets"))).resolve()

HOST = os.getenv("AI_SERVICE_HOST", "0.0.0.0")
PORT = int(os.getenv("AI_SERVICE_PORT", "8001"))

VISION_WEIGHTS_PATH = Path(
    os.getenv("YOLO_WEIGHTS_PATH", str(PROJECT_ROOT / "yolov8n.pt"))
).resolve()
AST_MODEL_ID = os.getenv(
    "AST_MODEL_ID", "MIT/ast-finetuned-audioset-10-10-0.4593"
)
FIRE_MODEL_PATH = Path(
    os.getenv("FIRE_MODEL_PATH", str(MODELS_DIR / "fire" / "fire_model.joblib"))
).resolve()

MAX_IMAGE_BYTES = int(os.getenv("MAX_IMAGE_BYTES", str(10 * 1024 * 1024)))
MAX_AUDIO_BYTES = int(os.getenv("MAX_AUDIO_BYTES", str(25 * 1024 * 1024)))
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_AUDIO_EXTENSIONS = {".wav", ".flac", ".ogg", ".mp3"}

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:8000,http://127.0.0.1:8000,http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
