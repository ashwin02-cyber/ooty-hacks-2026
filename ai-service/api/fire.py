"""
Modular Mission 1 (The Fireline) prediction route.
Validates request payload; returns HTTP 501 until Mission 1 dataset and model are finalized.
"""

from __future__ import annotations

from fastapi import APIRouter

from engines.fire_engine import FireEngine
from schemas.requests import FirePredictRequest
from schemas.responses import make_error_response
from utils.device import detect_device

router = APIRouter(prefix="/api/fire", tags=["fire"])
_fire_engine = FireEngine()


@router.post("/predict")
async def predict_fire(payload: FirePredictRequest):
    """Validate request payload and return documented HTTP 501 until Mission 1 model is trained."""
    return make_error_response(
        501,
        "NOT_IMPLEMENTED",
        (
            f"Received {len(payload.features)} feature(s), but POST /api/fire/predict "
            "is awaiting Mission 1 problem statement, dataset, and trained artifact."
        ),
        meta={"device": detect_device(), "model_ready": _fire_engine.is_ready()},
    )
