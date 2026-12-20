"""
Modular vision analysis route.
Validates image inputs and checks model weights; returns HTTP 501 until final mission schema is defined.
"""

from __future__ import annotations

from fastapi import APIRouter, File, UploadFile

from engines.vision_engine import ModelUnavailableError, VisionEngine
from schemas.responses import make_error_response
from utils.device import detect_device
from utils.file_validation import FileValidationError, validate_image_bytes

router = APIRouter(prefix="/api/vision", tags=["vision"])
_vision_engine = VisionEngine()


@router.post("/analyze")
async def analyze_vision(file: UploadFile = File(...)):
    """Validate uploaded image and return documented HTTP 501 until mission schema is finalized."""
    data = await file.read()
    try:
        width, height, fmt = validate_image_bytes(file.filename, data)
    except FileValidationError as exc:
        return make_error_response(exc.status_code, exc.code, exc.message)

    try:
        _vision_engine.ensure_weights_exist()
    except ModelUnavailableError as exc:
        return make_error_response(
            503,
            "MODEL_UNAVAILABLE",
            str(exc),
            meta={"device": detect_device()},
        )

    return make_error_response(
        501,
        "NOT_IMPLEMENTED",
        (
            f"Vision input validated ({fmt} {width}x{height}), but POST /api/vision/analyze "
            "mission-specific inference schema is awaiting Ooty Hacks 2026 kickoff."
        ),
        meta={"device": detect_device(), "model": _vision_engine.weights_path.name},
    )
