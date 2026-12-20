"""FastAPI AI service endpoint, error-handling, and schema tests."""

from __future__ import annotations

import io
import sys
import wave
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVICE_DIR = PROJECT_ROOT / "ai-service"
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

import main as ai_main  # noqa: E402
from utils.device import detect_device  # noqa: E402

client = TestClient(ai_main.app)


def _make_png_bytes(width: int = 64, height: int = 64) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=(40, 120, 60)).save(buf, format="PNG")
    return buf.getvalue()


def _make_wav_bytes(duration_s: float = 0.5, sr: int = 16000) -> bytes:
    buf = io.BytesIO()
    samples = (0.1 * np.sin(2 * np.pi * 440 * np.linspace(0, duration_s, int(sr * duration_s), False)) * 32767).astype(
        np.int16
    )
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(samples.tobytes())
    return buf.getvalue()


def test_health_endpoint_contract() -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body == {
        "status": "ok",
        "service": "ai-service",
        "device": detect_device(),
    }


def test_vision_valid_input_returns_documented_501() -> None:
    resp = client.post(
        "/api/vision/analyze",
        files={"file": ("sample.png", _make_png_bytes(), "image/png")},
    )
    assert resp.status_code == 501
    body = resp.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "NOT_IMPLEMENTED"
    assert body["meta"]["device"] == detect_device()


def test_vision_corrupt_image_returns_400() -> None:
    resp = client.post(
        "/api/vision/analyze",
        files={"file": ("broken.jpg", b"not-a-valid-image", "image/jpeg")},
    )
    assert resp.status_code == 400
    body = resp.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "INVALID_IMAGE"


def test_vision_unsupported_extension_returns_415() -> None:
    resp = client.post(
        "/api/vision/analyze",
        files={"file": ("payload.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 415
    body = resp.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_audio_valid_input_returns_documented_501() -> None:
    resp = client.post(
        "/api/audio/analyze",
        files={"file": ("tone.wav", _make_wav_bytes(), "audio/wav")},
    )
    assert resp.status_code == 501
    body = resp.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "NOT_IMPLEMENTED"
    assert body["meta"]["device"] == detect_device()


def test_audio_corrupt_or_unsupported_returns_error_envelope() -> None:
    bad_wav = client.post(
        "/api/audio/analyze",
        files={"file": ("bad.wav", b"corrupt-audio-bytes", "audio/wav")},
    )
    assert bad_wav.status_code == 400
    assert bad_wav.json()["ok"] is False
    assert bad_wav.json()["error"]["code"] == "INVALID_AUDIO"

    bad_ext = client.post(
        "/api/audio/analyze",
        files={"file": ("bad.exe", b"mz", "application/octet-stream")},
    )
    assert bad_ext.status_code == 415
    assert bad_ext.json()["ok"] is False
    assert bad_ext.json()["error"]["code"] == "UNSUPPORTED_AUDIO_FORMAT"


def test_fire_predict_returns_documented_501_and_validates_payload() -> None:
    bad = client.post("/api/fire/predict", json={"features": {}})
    assert bad.status_code == 422
    assert bad.json()["ok"] is False
    assert bad.json()["error"]["code"] == "VALIDATION_ERROR"

    ok_req = client.post("/api/fire/predict", json={"features": {"temperature": 31.5}})
    assert ok_req.status_code == 501
    assert ok_req.json()["ok"] is False
    assert ok_req.json()["error"]["code"] == "NOT_IMPLEMENTED"
