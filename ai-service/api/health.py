"""
Health endpoint reporting dynamic inference device availability.
"""

from __future__ import annotations

from fastapi import APIRouter

from schemas.responses import HealthResponse
from utils.device import detect_device

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return service status and dynamically detected inference device."""
    return HealthResponse(
        status="ok",
        service="ai-service",
        device=detect_device(),
    )
