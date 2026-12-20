"""Vision engine unit tests: YOLO loading, inference, missing weights, and GPU cleanup."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVICE_DIR = PROJECT_ROOT / "ai-service"
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from engines.vision_engine import ModelUnavailableError, VisionEngine  # noqa: E402


def test_missing_yolo_weights_raises_clean_error() -> None:
    engine = VisionEngine(weights_path=PROJECT_ROOT / "does_not_exist_yolov8.pt")
    with pytest.raises(ModelUnavailableError):
        engine.ensure_weights_exist()


def test_yolov8n_loads_and_runs_inference_then_unloads() -> None:
    engine = VisionEngine(weights_path=PROJECT_ROOT / "yolov8n.pt")
    img = Image.fromarray(np.full((416, 416, 3), 128, dtype=np.uint8))
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        img.save(tmp_path)
        result = engine.predict_image_path(tmp_path, conf=0.25, imgsz=416)
        assert result["model"] == "yolov8n.pt"
        assert result["device"] in {"cuda", "cpu"}
        assert isinstance(result["detections"], list)
        assert result["processing_time_ms"] >= 0
    finally:
        engine.unload()
        tmp_path.unlink(missing_ok=True)
