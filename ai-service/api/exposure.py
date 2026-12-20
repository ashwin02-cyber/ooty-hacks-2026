"""
Modular Mission 1 (The Fireline) Firefighter Exposure Assessment route.
"""

from __future__ import annotations

import time

from fastapi import APIRouter

from engines.exposure_engine import FirefighterExposureEngine
from schemas.fire_assessment import FirefighterExposureRequest
from schemas.responses import ApiSuccessResponse, MetaInfo
from utils.device import detect_device

router = APIRouter(prefix="/api/fire/exposure", tags=["fire-exposure"])
_exposure_engine = FirefighterExposureEngine()


@router.post("/assess", response_model=ApiSuccessResponse)
async def assess_firefighter_exposure(payload: FirefighterExposureRequest):
    """Assess firefighter exposure from current fire grid, optional predicted threat, and wind."""
    start = time.perf_counter()
    result = _exposure_engine.assess(payload)
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)

    return ApiSuccessResponse(
        ok=True,
        data=result.model_dump(mode="json"),
        meta=MetaInfo(
            model="firefighter-exposure-heuristic-v1",
            device=detect_device(),
            processing_time_ms=elapsed_ms,
        ),
    )
