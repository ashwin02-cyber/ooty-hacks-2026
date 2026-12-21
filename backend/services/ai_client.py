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


_VALID_CELL_STATES = {"UNBURNED", "BURNING", "BURNED"}
_VALID_PREDICTED_STATUSES = {"MISSING", "EMPTY", "AVAILABLE"}
_VALID_EXPOSURE_SEVERITIES = {"LOW", "MODERATE", "HIGH", "CRITICAL"}
_VALID_EXPOSURE_COMPLETENESS = {"COMPLETE", "PARTIAL"}
_VALID_IMPACT_COMPLETENESS = {"COMPLETE", "INCOMPLETE"}
_VALID_REGION_TYPES = {"RESIDENTIAL", "ENVIRONMENTAL", "INFRASTRUCTURE", "OTHER"}
_VALID_REGIONAL_CLASSES = {
    "NONE",
    "THREATENED",
    "PARTIALLY_AFFECTED",
    "EXTENSIVELY_AFFECTED",
    "INDETERMINATE",
}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_num(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and len(value) > 0


def _is_str_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _is_valid_coord_pair(value: Any) -> bool:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return False
    r, c = value
    return _is_int(r) and _is_int(c) and 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE


def validate_meta_info(meta: Any) -> tuple[bool, Optional[str]]:
    """
    Validate AI response meta object strictly against the authoritative
    ai-service/schemas/responses.py MetaInfo contract:
        model: str | None = None
        device: str | None = None
        processing_time_ms: float = 0.0
    Does not invent stricter constraints than MetaInfo defines.
    """
    if not isinstance(meta, dict):
        return False, "AI response meta must be an object"

    if "model" in meta and meta["model"] is not None and not isinstance(meta["model"], str):
        return False, "AI response meta.model must be a string or null"

    if "device" in meta and meta["device"] is not None and not isinstance(meta["device"], str):
        return False, "AI response meta.device must be a string or null"

    if "processing_time_ms" in meta:
        pt = meta["processing_time_ms"]
        if not _is_finite_num(pt):
            return False, "AI response meta.processing_time_ms must be a finite number"

    return True, None


def validate_exposure_assessment_data(
    data: dict[str, Any],
    request_payload: Optional[dict[str, Any]] = None,
) -> tuple[bool, Optional[str]]:
    """Validate FirefighterExposureResult against the AI-service Pydantic contract."""
    req = request_payload or {}

    required_keys = (
        "incident_id",
        "simulation_step",
        "firefighter_id",
        "station_id",
        "firefighter_row",
        "firefighter_col",
        "firefighter_cell_state",
        "in_active_fire",
        "in_burned_cell",
        "nearest_active_fire_distance_m",
        "nearest_active_fire_cell",
        "predicted_threat_status",
        "intersects_predicted_threat",
        "wind_speed_mps",
        "wind_direction_deg",
        "wind_alignment",
        "is_downwind_of_fire",
        "exposure_severity",
        "heuristic_score",
        "score_type",
        "is_calibrated_probability",
        "reason_codes",
        "recommended_precaution",
        "assessment_completeness",
        "missing_data",
        "limitations",
    )
    missing = [k for k in required_keys if k not in data]
    if missing:
        return False, f"Exposure response missing required field(s): {missing}"

    if not _is_non_empty_str(data["incident_id"]):
        return False, "Exposure response has invalid incident_id"
    if "incident_id" in req and data["incident_id"] != req["incident_id"]:
        return False, "Exposure response incident_id does not match request"

    if not _is_int(data["simulation_step"]) or data["simulation_step"] < 0:
        return False, "Exposure response has invalid simulation_step"
    if "simulation_step" in req and data["simulation_step"] != req["simulation_step"]:
        return False, "Exposure response simulation_step does not match request"

    if not _is_non_empty_str(data["firefighter_id"]):
        return False, "Exposure response has invalid firefighter_id"
    if "firefighter_id" in req and data["firefighter_id"] != req["firefighter_id"]:
        return False, "Exposure response firefighter_id does not match request"

    if data["station_id"] is not None and not _is_non_empty_str(data["station_id"]):
        return False, "Exposure response has invalid station_id"
    if "station_id" in req and data["station_id"] != req["station_id"]:
        return False, "Exposure response station_id does not match request"

    for coord_key in ("firefighter_row", "firefighter_col"):
        val = data[coord_key]
        if not _is_int(val) or not (0 <= val < GRID_SIZE):
            return False, f"Exposure response has invalid {coord_key}"
        if coord_key in req and val != req[coord_key]:
            return False, f"Exposure response {coord_key} does not match request"

    if data["firefighter_cell_state"] not in _VALID_CELL_STATES:
        return False, "Exposure response has invalid firefighter_cell_state"

    if not isinstance(data["in_active_fire"], bool) or not isinstance(data["in_burned_cell"], bool):
        return False, "Exposure response fire boolean flags must be booleans"

    dist = data["nearest_active_fire_distance_m"]
    if dist is not None and (not _is_finite_num(dist) or float(dist) < 0.0):
        return False, "Exposure response has invalid nearest_active_fire_distance_m"

    nearest_cell = data["nearest_active_fire_cell"]
    if nearest_cell is not None and not _is_valid_coord_pair(nearest_cell):
        return False, "Exposure response has invalid nearest_active_fire_cell"

    if data["predicted_threat_status"] not in _VALID_PREDICTED_STATUSES:
        return False, "Exposure response has invalid predicted_threat_status"

    if data["intersects_predicted_threat"] is not None and not isinstance(
        data["intersects_predicted_threat"], bool
    ):
        return False, "Exposure response has invalid intersects_predicted_threat"

    ws = data["wind_speed_mps"]
    if ws is not None and (not _is_finite_num(ws) or float(ws) < 0.0):
        return False, "Exposure response has invalid wind_speed_mps"

    wd = data["wind_direction_deg"]
    if wd is not None and (not _is_finite_num(wd) or not (0.0 <= float(wd) < 360.0)):
        return False, "Exposure response has invalid wind_direction_deg"

    wa = data["wind_alignment"]
    if wa is not None and (not _is_finite_num(wa) or not (-1.0 <= float(wa) <= 1.0)):
        return False, "Exposure response has invalid wind_alignment"

    if data["is_downwind_of_fire"] is not None and not isinstance(
        data["is_downwind_of_fire"], bool
    ):
        return False, "Exposure response has invalid is_downwind_of_fire"

    if data["exposure_severity"] not in _VALID_EXPOSURE_SEVERITIES:
        return False, "Exposure response has invalid exposure_severity"

    score = data["heuristic_score"]
    if not _is_finite_num(score) or not (0.0 <= float(score) <= 1.0):
        return False, "Exposure response has an invalid heuristic_score"

    if data["score_type"] != "HEURISTIC_RULE_BASED":
        return False, "Exposure response has an unexpected score_type"

    if data["is_calibrated_probability"] is not False:
        return False, "Exposure score must not be represented as a calibrated probability"

    if not _is_non_empty_str(data["recommended_precaution"]):
        return False, "Exposure response has invalid recommended_precaution"

    if data["assessment_completeness"] not in _VALID_EXPOSURE_COMPLETENESS:
        return False, "Exposure response has invalid assessment_completeness"

    for list_key in ("reason_codes", "missing_data", "limitations"):
        if not _is_str_list(data[list_key]):
            return False, f"Exposure response has invalid {list_key}"

    return True, None


def validate_impact_assessment_data(
    data: dict[str, Any],
    request_payload: Optional[dict[str, Any]] = None,
) -> tuple[bool, Optional[str]]:
    """Validate RegionalImpactResult against the AI-service Pydantic contract."""
    req = request_payload or {}
    max_cells = GRID_SIZE * GRID_SIZE

    required_keys = (
        "incident_id",
        "simulation_step",
        "grid_burning_cells_count",
        "grid_burned_cells_count",
        "grid_affected_area_ha",
        "predicted_threat_status",
        "predicted_threatened_cells_count",
        "region_assessments",
        "assessment_completeness",
        "missing_data",
        "limitations",
    )
    missing = [k for k in required_keys if k not in data]
    if missing:
        return False, f"Impact response missing required field(s): {missing}"

    if not _is_non_empty_str(data["incident_id"]):
        return False, "Impact response has invalid incident_id"
    if "incident_id" in req and data["incident_id"] != req["incident_id"]:
        return False, "Impact response incident_id does not match request"

    if not _is_int(data["simulation_step"]) or data["simulation_step"] < 0:
        return False, "Impact response has invalid simulation_step"
    if "simulation_step" in req and data["simulation_step"] != req["simulation_step"]:
        return False, "Impact response simulation_step does not match request"

    for cnt_key in ("grid_burning_cells_count", "grid_burned_cells_count"):
        cnt = data[cnt_key]
        if not _is_int(cnt) or not (0 <= cnt <= max_cells):
            return False, f"Impact response has invalid {cnt_key}"

    if not _is_finite_num(data["grid_affected_area_ha"]) or float(data["grid_affected_area_ha"]) < 0.0:
        return False, "Impact response has invalid grid_affected_area_ha"

    if data["predicted_threat_status"] not in _VALID_PREDICTED_STATUSES:
        return False, "Impact response has invalid predicted_threat_status"

    pt_cnt = data["predicted_threatened_cells_count"]
    if pt_cnt is not None and (not _is_int(pt_cnt) or not (0 <= pt_cnt <= max_cells)):
        return False, "Impact response has invalid predicted_threatened_cells_count"

    if data["assessment_completeness"] not in _VALID_IMPACT_COMPLETENESS:
        return False, "Impact response has invalid assessment_completeness"

    for list_key in ("missing_data", "limitations"):
        if not _is_str_list(data[list_key]):
            return False, f"Impact response has invalid {list_key}"

    reg_list = data["region_assessments"]
    if not isinstance(reg_list, list):
        return False, "Impact response is missing region_assessments"

    reg_required = (
        "region_id",
        "region_type",
        "total_cells",
        "already_affected_cells_count",
        "burning_cells_count",
        "burned_cells_count",
        "already_affected_area_ha",
        "currently_threatened_cells_count",
        "currently_threatened_area_ha",
        "unclassified_cells_count",
        "unthreatened_cells_count",
        "exposure_classification",
        "asset_assessment_complete",
        "supporting_evidence",
        "reason_codes",
    )

    seen_ids: set[str] = set()
    req_region_types: dict[str, str] = {}
    if isinstance(req.get("regions"), list):
        for rdef in req["regions"]:
            if isinstance(rdef, dict) and _is_non_empty_str(rdef.get("region_id")):
                req_region_types[rdef["region_id"]] = str(rdef.get("region_type", ""))

    for idx, item in enumerate(reg_list):
        if not isinstance(item, dict):
            return False, f"region_assessments[{idx}] must be an object"
        reg_missing = [k for k in reg_required if k not in item]
        if reg_missing:
            return False, f"region_assessments[{idx}] missing field(s): {reg_missing}"

        rid = item["region_id"]
        if not _is_non_empty_str(rid):
            return False, f"region_assessments[{idx}] has invalid region_id"
        if rid in seen_ids:
            return False, f"Duplicate region_id in region_assessments: {rid}"
        seen_ids.add(rid)

        if item["region_type"] not in _VALID_REGION_TYPES:
            return False, f"region_assessments[{idx}] has invalid region_type"
        if rid in req_region_types and req_region_types[rid] and item["region_type"] != req_region_types[rid]:
            return False, f"region_assessments[{idx}] region_type does not match request for {rid}"

        if not _is_int(item["total_cells"]) or item["total_cells"] < 1:
            return False, f"region_assessments[{idx}] has invalid total_cells"

        for cnt_key in (
            "already_affected_cells_count",
            "burning_cells_count",
            "burned_cells_count",
            "currently_threatened_cells_count",
            "unclassified_cells_count",
            "unthreatened_cells_count",
        ):
            val = item[cnt_key]
            if not _is_int(val) or val < 0:
                return False, f"region_assessments[{idx}] has invalid {cnt_key}"

        if item["burning_cells_count"] + item["burned_cells_count"] != item["already_affected_cells_count"]:
            return False, f"region_assessments[{idx}] affected cell counts are inconsistent"

        total_accounted = (
            item["already_affected_cells_count"]
            + item["currently_threatened_cells_count"]
            + item["unclassified_cells_count"]
            + item["unthreatened_cells_count"]
        )
        if total_accounted != item["total_cells"]:
            return False, f"region_assessments[{idx}] cell counts do not sum to total_cells"

        for area_key in ("already_affected_area_ha", "currently_threatened_area_ha"):
            val = item[area_key]
            if not _is_finite_num(val) or float(val) < 0.0:
                return False, f"region_assessments[{idx}] has invalid {area_key}"

        if item["exposure_classification"] not in _VALID_REGIONAL_CLASSES:
            return False, f"region_assessments[{idx}] has invalid exposure_classification"

        if not isinstance(item["asset_assessment_complete"], bool):
            return False, f"region_assessments[{idx}] has invalid asset_assessment_complete"

        for list_key in ("supporting_evidence", "reason_codes"):
            if not _is_str_list(item[list_key]):
                return False, f"region_assessments[{idx}] has invalid {list_key}"

    if isinstance(req.get("regions"), list):
        expected_ids = set(req_region_types.keys())
        if seen_ids != expected_ids:
            return (
                False,
                f"Impact response region_ids {sorted(seen_ids)} do not match requested {sorted(expected_ids)}",
            )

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

    def _post_assessment(
        self,
        *,
        endpoint: str,
        request_payload: dict[str, Any],
        assessment_type: str,
    ) -> dict[str, Any]:
        """Send an assessment request and safely validate its response."""
        url = f"{self.base_url}{endpoint}"

        base_result = {
            "available": False,
            "status": None,
            "error": None,
            "assessment": None,
            "meta": {},
            "source": url,
            "fetched_at": _utc_now(),
        }

        if not isinstance(request_payload, dict):
            return {
                **base_result,
                "status": "invalid_input",
                "error": "Assessment request must be a dictionary",
            }

        try:
            response = requests.post(
                url,
                json=request_payload,
                timeout=self.timeout_seconds,
            )

            if response.status_code >= 400:
                return {
                    **base_result,
                    "status": "error",
                    "error": f"AI service HTTP {response.status_code}",
                }

            payload = response.json()

        except requests.Timeout:
            return {
                **base_result,
                "status": "timeout",
                "error": (
                    f"{assessment_type} assessment timed out after "
                    f"{self.timeout_seconds}s"
                ),
            }

        except requests.exceptions.InvalidJSONError as exc:
            return {
                **base_result,
                "status": "invalid_input",
                "error": (
                    f"{assessment_type} assessment payload could not be "
                    f"serialized as valid JSON: {exc}"
                ),
            }

        except requests.RequestException as exc:
            return {
                **base_result,
                "status": "unavailable",
                "error": (
                    f"AI service unreachable "
                    f"({exc.__class__.__name__})"
                ),
            }

        except ValueError as exc:
            return {
                **base_result,
                "status": "invalid_output",
                "error": f"AI service returned invalid JSON: {exc}",
            }

        if not isinstance(payload, dict) or payload.get("ok") is not True:
            return {
                **base_result,
                "status": "invalid_output",
                "error": "AI response has an invalid success envelope",
            }

        data = payload.get("data")

        if not isinstance(data, dict):
            return {
                **base_result,
                "status": "invalid_output",
                "error": "AI response is missing its data object",
            }

        if "meta" not in payload:
            return {
                **base_result,
                "status": "invalid_output",
                "error": "AI response is missing required meta object",
            }
        meta = payload["meta"]
        meta_valid, meta_err = validate_meta_info(meta)
        if not meta_valid:
            return {
                **base_result,
                "status": "invalid_output",
                "error": meta_err,
            }

        if assessment_type == "exposure":
            valid, err = validate_exposure_assessment_data(data, request_payload)
            if not valid:
                return {
                    **base_result,
                    "status": "invalid_output",
                    "error": err,
                }

        elif assessment_type == "impact":
            valid, err = validate_impact_assessment_data(data, request_payload)
            if not valid:
                return {
                    **base_result,
                    "status": "invalid_output",
                    "error": err,
                }

        return {
            **base_result,
            "available": True,
            "status": "ok",
            "assessment": data,
            "meta": meta,
        }

    def assess_exposure(
        self,
        request_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Assess one firefighter's exposure to the current fire situation."""
        return self._post_assessment(
            endpoint="/api/fire/exposure/assess",
            request_payload=request_payload,
            assessment_type="exposure",
        )

    def assess_impact(
        self,
        request_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Assess regional impact using the AI service."""
        return self._post_assessment(
            endpoint="/api/fire/impact/assess",
            request_payload=request_payload,
            assessment_type="impact",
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
        except requests.exceptions.InvalidJSONError as exc:
            return {
                "available": False,
                "status": "invalid_input",
                "error": (
                    f"Prediction request payload could not be "
                    f"serialized as valid JSON: {exc}"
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
