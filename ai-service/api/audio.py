"""
Modular audio analysis route.
Validates uploaded audio inputs; returns HTTP 501 until final mission schema is defined.
"""

from __future__ import annotations

from fastapi import APIRouter, File, UploadFile

from config import AST_MODEL_ID
from schemas.responses import make_error_response
from utils.device import detect_device
from utils.file_validation import FileValidationError, validate_audio_bytes

router = APIRouter(prefix="/api/audio", tags=["audio"])


@router.post("/analyze")
async def analyze_audio(file: UploadFile = File(...)):
    """Validate uploaded audio and return documented HTTP 501 until mission schema is finalized."""
    data = await file.read()
    try:
        sample_rate, duration_s = validate_audio_bytes(file.filename, data)
    except FileValidationError as exc:
        return make_error_response(exc.status_code, exc.code, exc.message)

    return make_error_response(
        501,
        "NOT_IMPLEMENTED",
        (
            f"Audio input validated ({sample_rate} Hz, {duration_s}s), but POST /api/audio/analyze "
            "mission-specific inference schema is awaiting Ooty Hacks 2026 kickoff."
        ),
        meta={"device": detect_device(), "model": AST_MODEL_ID},
    )
