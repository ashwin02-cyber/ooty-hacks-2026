"""Audio engine unit tests: local AST model loading, inference, and GPU cleanup."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVICE_DIR = PROJECT_ROOT / "ai-service"
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from engines.audio_engine import AudioEngine, AudioModelUnavailableError  # noqa: E402


def test_missing_audio_model_raises_clean_error() -> None:
    engine = AudioEngine(model_id="nonexistent/invalid-local-audio-model", local_files_only=True)
    with pytest.raises(AudioModelUnavailableError):
        engine.load()


def test_ast_loads_from_local_cache_and_runs_inference() -> None:
    engine = AudioEngine(local_files_only=True)
    sr = 16000
    t = np.linspace(0, 1.0, sr, endpoint=False, dtype=np.float32)
    waveform = 0.2 * np.sin(2.0 * np.pi * 440.0 * t)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        sf.write(str(tmp_path), waveform, sr)
        result = engine.predict_audio_path(tmp_path, top_k=3)
        assert result["device"] in {"cuda", "cpu"}
        assert len(result["predictions"]) == 3
        assert 0.0 <= result["predictions"][0]["confidence"] <= 1.0
    finally:
        engine.unload()
        tmp_path.unlink(missing_ok=True)
