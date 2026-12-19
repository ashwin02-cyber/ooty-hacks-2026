"""
Consistent response and error envelope schemas for the AI inference service.
"""

from __future__ import annotations

from typing import Any

from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "ai-service"
    device: str


class MetaInfo(BaseModel):
    model: str | None = None
    device: str | None = None
    processing_time_ms: float = 0.0


class ErrorDetail(BaseModel):
    code: str
    message: str


class ApiSuccessResponse(BaseModel):
    ok: bool = True
    data: dict[str, Any] = Field(default_factory=dict)
    meta: MetaInfo


class ApiErrorResponse(BaseModel):
    ok: bool = False
    error: ErrorDetail
    meta: dict[str, Any] = Field(default_factory=dict)


def make_error_response(
    status_code: int,
    code: str,
    message: str,
    meta: dict[str, Any] | None = None,
) -> JSONResponse:
    """Return a JSONResponse conforming strictly to the standard error envelope."""
    payload = ApiErrorResponse(
        ok=False,
        error=ErrorDetail(code=code, message=message),
        meta=meta or {},
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump())
