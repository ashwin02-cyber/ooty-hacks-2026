"""
Vision inference engine using Ultralytics YOLO with strict single-model GPU memory discipline.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

import torch
from ultralytics import YOLO

from config import VISION_WEIGHTS_PATH
from utils.device import cleanup_gpu_memory, detect_device, is_cuda_oom


class ModelUnavailableError(RuntimeError):
    """Raised when required model weights are missing or cannot be loaded."""


class VisionEngine:
    """Lazy-loading, sequential YOLO vision engine with safe VRAM cleanup."""

    def __init__(self, weights_path: Path = VISION_WEIGHTS_PATH) -> None:
        self.weights_path = Path(weights_path)
        self._model: YOLO | None = None
        self._loaded_device: str | None = None
        self._lock = threading.Lock()

    def ensure_weights_exist(self) -> None:
        if not self.weights_path.exists() or not self.weights_path.is_file():
            raise ModelUnavailableError(
                f"Vision model weights not found at: {self.weights_path}"
            )

    def load(self) -> tuple[YOLO, str]:
        with self._lock:
            self.ensure_weights_exist()
            device = detect_device()
            if self._model is None or self._loaded_device != device:
                self._model = YOLO(str(self.weights_path))
                self._model.to(device)
                self._loaded_device = device
            return self._model, device

    def unload(self) -> None:
        with self._lock:
            if self._model is not None:
                del self._model
                self._model = None
                self._loaded_device = None
                cleanup_gpu_memory()

    def predict_image_path(self, image_path: Path, conf: float = 0.35, imgsz: int = 416) -> dict[str, Any]:
        """Run real YOLO object detection on an image file (handles CUDA OOM gracefully)."""
        t0 = time.perf_counter()
        model, device = self.load()
        try:
            results = model.predict(
                source=str(image_path),
                imgsz=imgsz,
                conf=conf,
                device=device,
                verbose=False,
            )
        except Exception as exc:
            if is_cuda_oom(exc):
                cleanup_gpu_memory()
                # Fall back to CPU explicitly when GPU VRAM is exhausted
                device = "cpu"
                model.to("cpu")
                self._loaded_device = "cpu"
                results = model.predict(
                    source=str(image_path),
                    imgsz=imgsz,
                    conf=conf,
                    device="cpu",
                    verbose=False,
                )
            else:
                raise

        if torch.cuda.is_available() and device == "cuda":
            torch.cuda.synchronize()

        detections = []
        for box in results[0].boxes:
            cls_id = int(box.cls[0])
            detections.append(
                {
                    "class": model.names[cls_id],
                    "confidence": round(float(box.conf[0]), 4),
                    "bbox_xyxy": [round(float(v), 2) for v in box.xyxy[0].tolist()],
                }
            )

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "detections": detections,
            "count": len(detections),
            "model": self.weights_path.name,
            "device": device,
            "processing_time_ms": elapsed_ms,
        }
