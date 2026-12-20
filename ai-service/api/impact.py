"""
Modular Mission 1 (The Fireline) Regional Impact Assessment route.
"""

from __future__ import annotations

import time

from fastapi import APIRouter

from engines.impact_engine import RegionalImpactEngine
from schemas.fire_assessment import RegionalImpactRequest
from schemas.responses import ApiSuccessResponse, MetaInfo
from utils.device import detect_device

router = APIRouter(prefix="/api/fire/impact", tags=["fire-impact"])
_impact_engine = RegionalImpactEngine()


@router.post("/assess", response_model=ApiSuccessResponse)
async def assess_regional_impact(payload: RegionalImpactRequest):
    """Assess fire-affected and predicted-threatened overlap across defined regions."""
    start = time.perf_counter()
    result = _impact_engine.assess(payload)
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)

    return ApiSuccessResponse(
        ok=True,
        data=result.model_dump(mode="json"),
        meta=MetaInfo(
            model="regional-impact-evidence-v1",
            device=detect_device(),
            processing_time_ms=elapsed_ms,
        ),
    )
