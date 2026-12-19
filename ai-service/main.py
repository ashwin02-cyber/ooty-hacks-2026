"""
FastAPI entrypoint for the Ooty Hacks 2026 modular AI/ML Inference Service.
Launch from E:\\OotyHacks2026\\ai-service:
    uvicorn main:app --host 0.0.0.0 --port 8001
Or from E:\\OotyHacks2026:
    uvicorn main:app --app-dir ai-service --host 0.0.0.0 --port 8001
"""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parent
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from api.audio import router as audio_router
from api.exposure import router as exposure_router
from api.fire import router as fire_router
from api.health import router as health_router
from api.impact import router as impact_router
from api.vision import router as vision_router
from config import CORS_ORIGINS, LOGS_DIR
from schemas.responses import make_error_response
from utils.device import cleanup_gpu_memory, get_device_info
from utils.logging_config import setup_logging

logger = setup_logging(LOGS_DIR)


@asynccontextmanager
async def lifespan(app: FastAPI):
    info = get_device_info()
    logger.info("AI service starting on device=%s info=%s", info["device"], info)
    yield
    cleanup_gpu_memory()
    logger.info("AI service shutdown complete; GPU cache released.")


app = FastAPI(
    title="Ooty Hacks 2026 AI/ML Inference Service",
    version="0.1.0",
    description="Mission-agnostic modular AI inference service for Team CatalystCoders.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return make_error_response(
        status_code=exc.status_code,
        code=f"HTTP_{exc.status_code}",
        message=str(exc.detail),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return make_error_response(
        status_code=422,
        code="VALIDATION_ERROR",
        message="Invalid request payload.",
        meta={"details": exc.errors()},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return make_error_response(
        status_code=500,
        code="INTERNAL_SERVER_ERROR",
        message="An unexpected internal error occurred.",
    )


app.include_router(health_router)
app.include_router(vision_router)
app.include_router(audio_router)
app.include_router(fire_router)
app.include_router(exposure_router)
app.include_router(impact_router)
