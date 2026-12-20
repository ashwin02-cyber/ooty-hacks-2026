"""
Audio intelligence engine using MIT AST from the local E: Hugging Face cache.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

import librosa
import torch
from transformers import AutoFeatureExtractor, AutoModelForAudioClassification

from config import AST_MODEL_ID
from utils.device import cleanup_gpu_memory, detect_device, is_cuda_oom


class AudioModelUnavailableError(RuntimeError):
    """Raised when the local audio model cannot be loaded from cache."""


class AudioEngine:
    """Lazy-loading AST audio classifier with local cache enforcement and OOM fallback."""

    def __init__(self, model_id: str = AST_MODEL_ID, local_files_only: bool = True) -> None:
        self.model_id = model_id
        self.local_files_only = local_files_only
        self._extractor: AutoFeatureExtractor | None = None
        self._model: AutoModelForAudioClassification | None = None
        self._device: str | None = None
        self._lock = threading.Lock()

    def load(self) -> tuple[AutoFeatureExtractor, AutoModelForAudioClassification, str]:
        with self._lock:
            device = detect_device()
            if self._model is None or self._extractor is None or self._device != device:
                try:
                    self._extractor = AutoFeatureExtractor.from_pretrained(
                        self.model_id, local_files_only=self.local_files_only
                    )
                    self._model = AutoModelForAudioClassification.from_pretrained(
                        self.model_id, local_files_only=self.local_files_only
                    )
                    self._model.to(device)
                    self._model.eval()
                    self._device = device
                except Exception as exc:
                    raise AudioModelUnavailableError(
                        f"Failed to load audio model '{self.model_id}': {exc}"
                    ) from exc
            return self._extractor, self._model, self._device

    def unload(self) -> None:
        with self._lock:
            if self._model is not None or self._extractor is not None:
                del self._model, self._extractor
                self._model = None
                self._extractor = None
                self._device = None
                cleanup_gpu_memory()

    def predict_audio_path(self, audio_path: Path, top_k: int = 5) -> dict[str, Any]:
        """Run AST inference on an audio file (16 kHz mono)."""
        t0 = time.perf_counter()
        extractor, model, device = self.load()
        signal, sr = librosa.load(str(audio_path), sr=16000, mono=True)
        inputs = extractor(signal, sampling_rate=sr, return_tensors="pt")

        try:
            dev_inputs = {k: v.to(device) for k, v in inputs.items()}
            with torch.no_grad():
                logits = model(**dev_inputs).logits
        except Exception as exc:
            if is_cuda_oom(exc):
                cleanup_gpu_memory()
                device = "cpu"
                model.to("cpu")
                self._device = "cpu"
                dev_inputs = {k: v.to("cpu") for k, v in inputs.items()}
                with torch.no_grad():
                    logits = model(**dev_inputs).logits
            else:
                raise

        if torch.cuda.is_available() and device == "cuda":
            torch.cuda.synchronize()

        probs = torch.softmax(logits, dim=-1)[0]
        k = max(1, min(top_k, probs.shape[0]))
        scores, indices = torch.topk(probs, k=k)
        predictions = [
            {
                "label": model.config.id2label[int(idx)],
                "confidence": round(float(score), 4),
            }
            for score, idx in zip(scores.tolist(), indices.tolist())
        ]
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "predictions": predictions,
            "model": self.model_id,
            "device": device,
            "processing_time_ms": elapsed_ms,
        }
