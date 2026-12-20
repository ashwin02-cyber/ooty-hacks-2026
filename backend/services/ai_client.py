"""
Backend adapter for communicating with the external Fireline AI/ML FastAPI service.

Architecture invariant:
    AI/ML Service -> Main FastAPI Backend -> React Frontend
The frontend never communicates directly with the AI service.

Reliability rules:
- Configurable via AI_SERVICE_URL and AI_SERVICE_TIMEOUT_SECONDS.
- Validates both request payloads and returned prediction values (bounds [0,1],
  no NaN/Infinity, valid 64x64 coordinates).
- Gracefully reports timeout, unavailable, or invalid-output states.
- NEVER silently substitutes fabricated/random predictions when offline.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Optional

import requests

from backend.config.settings import (
    AI_SERVICE_TIMEOUT_SECONDS,
    AI_SERVICE_URL,
    GRID_SIZE,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _is_valid_prob(value: Any) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    f = float(value)
    return not (math.isnan(f) or math.isinf(f)) and 0.0 <= f <= 1.0


def validate_prediction_payload(payload: dict[str, Any]) -> tuple[bool, Optional[str]]:
    """Validate structure and numerical bounds of AI service response."""
    if not isinstance(payload, dict):
        return False, "AI response is not a JSON object"
    if payload.get("ok") is not True:
        return False, str(payload.get("error") or "AI service returned ok=false")

    data = payload.get("data")
    if not isinstance(data, dict):
        return False, "AI response missing 'data' object"

    for key in ("ignition_probability", "environmental_risk_score"):
        if key in data and not _is_valid_prob(data[key]):
            return False, f"Invalid probability value for '{key}'"

    cell_preds = data.get("cell_predictions", [])
    if not isinstance(cell_preds, list):
        return False, "'cell_predictions' must be a list"

    for item in cell_preds:
        if not isinstance(item, dict):
            return False, "Invalid cell prediction entry"
        r, c = item.get("row"), item.get("col")
        if (
            not isinstance(r, int)
            or not isinstance(c, int)
            or not (0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE)
        ):
            return False, f"Out-of-bounds cell prediction coordinates: ({r}, {c})"
        prob = item.get("predicted_spread_probability")
        if not _is_valid_prob(prob):
            return False, f"Invalid spread probability at ({r}, {c}): {prob}"

    return True, None


class AIServiceClient:
    """HTTP client adapter wrapping the standalone Fireline AI/ML service."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
    ):
        self.base_url = (base_url or AI_SERVICE_URL).rstrip("/")
        self.timeout_seconds = (
            float(timeout_seconds)
            if timeout_seconds is not None
            else float(AI_SERVICE_TIMEOUT_SECONDS)
        )

    def check_health(self) -> dict[str, Any]:
        """Probe AI service /health endpoint without raising unhandled exceptions."""
        url = f"{self.base_url}/health"
        try:
            resp = requests.get(url, timeout=self.timeout_seconds)
            resp.raise_for_status()
            body = resp.json()
            return {
                "available": body.get("status") == "ok",
                "url": self.base_url,
                "status": "ok" if body.get("status") == "ok" else "degraded",
                "details": body,
                "checked_at": _utc_now(),
            }
        except requests.Timeout:
            return {
                "available": False,
                "url": self.base_url,
                "status": "timeout",
                "error": f"AI service timed out after {self.timeout_seconds}s",
                "checked_at": _utc_now(),
            }
        except requests.RequestException as exc:
            return {
                "available": False,
                "url": self.base_url,
                "status": "unavailable",
                "error": f"AI service unreachable: {exc}",
                "checked_at": _utc_now(),
            }
        except ValueError as exc:
            return {
                "available": False,
                "url": self.base_url,
                "status": "invalid_output",
                "error": f"AI service returned invalid JSON: {exc}",
                "checked_at": _utc_now(),
            }

    def predict_risk(
        self,
        *,
        simulation_id: str,
        prediction_step: int,
        cells: list[dict[str, Any]],
        horizon_steps: int = 2,
    ) -> dict[str, Any]:
        """
        Request wildfire risk and spread predictions from the AI service.
        Returns a structured envelope clearly distinguishing live AI output
        from unavailable/timeout/invalid responses.
        """
        if not cells:
            return {
                "available": False,
                "status": "invalid_input",
                "error": "No cells supplied for prediction",
                "predictions": None,
                "fetched_at": _utc_now(),
            }

        url = f"{self.base_url}/predict/risk"
        request_body = {
            "simulation_id": simulation_id,
            "prediction_step": int(prediction_step),
            "horizon_steps": int(horizon_steps),
            "cells": cells,
        }

        try:
            resp = requests.post(url, json=request_body, timeout=self.timeout_seconds)
            if resp.status_code >= 400:
                return {
                    "available": False,
                    "status": "error",
                    "error": f"AI service HTTP {resp.status_code}",
                    "predictions": None,
                    "source": self.base_url,
                    "fetched_at": _utc_now(),
                }
            payload = resp.json()
        except requests.Timeout:
            return {
                "available": False,
                "status": "timeout",
                "error": (
                    f"AI service request timed out after {self.timeout_seconds}s. "
                    "Offline simulation remains operational without AI predictions."
                ),
                "predictions": None,
                "source": self.base_url,
                "fetched_at": _utc_now(),
            }
        except requests.RequestException as exc:
            return {
                "available": False,
                "status": "unavailable",
                "error": (
                    f"AI service unreachable at {self.base_url} ({exc.__class__.__name__}). "
                    "Offline simulation remains operational without AI predictions."
                ),
                "predictions": None,
                "source": self.base_url,
                "fetched_at": _utc_now(),
            }
        except ValueError as exc:
            return {
                "available": False,
                "status": "invalid_output",
                "error": f"AI service returned invalid JSON: {exc}",
                "predictions": None,
                "source": self.base_url,
                "fetched_at": _utc_now(),
            }

        valid, err = validate_prediction_payload(payload)
        if not valid:
            return {
                "available": False,
                "status": "invalid_output",
                "error": f"AI prediction validation failed: {err}",
                "predictions": None,
                "source": self.base_url,
                "fetched_at": _utc_now(),
            }

        return {
            "available": True,
            "status": "ok",
            "error": None,
            "predictions": payload["data"],
            "meta": payload.get("meta", {}),
            "source": self.base_url,
            "fetched_at": _utc_now(),
        }
