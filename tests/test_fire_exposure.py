"""
Unit & API tests for Mission 01 (The Fireline) Firefighter Exposure Assessment Engine.

All grids, firefighter coordinates, and wind inputs in this file are
SYNTHETIC TEST FIXTURES, not operational or real-world records.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVICE_DIR = PROJECT_ROOT / "ai-service"
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

import main as ai_main  # noqa: E402
from engines.exposure_engine import FirefighterExposureEngine  # noqa: E402
from schemas.fire_assessment import (  # noqa: E402
    ExposureSeverity,
    FirefighterExposureRequest,
    WindInfo,
)
from simulation.wildfire import GRID_SIZE, CellState  # noqa: E402

client = TestClient(ai_main.app)


def _synthetic_grid(
    burning: list[tuple[int, int]] | None = None,
    burned: list[tuple[int, int]] | None = None,
) -> list[list[int]]:
    grid = [[int(CellState.UNBURNED)] * GRID_SIZE for _ in range(GRID_SIZE)]
    for r, c in burning or []:
        grid[r][c] = int(CellState.BURNING)
    for r, c in burned or []:
        grid[r][c] = int(CellState.BURNED)
    return grid


def test_valid_exposure_assessment_downwind_and_upwind():
    engine = FirefighterExposureEngine()
    # Synthetic active fire at (32, 32), West wind (270 deg -> blows East, +col)
    grid = _synthetic_grid(burning=[(32, 32)])

    downwind_req = FirefighterExposureRequest(
        incident_id="SYN-INC-001",
        simulation_step=3,
        fire_grid=grid,
        predicted_threatened_cells=[(32, 35), (32, 36)],
        firefighter_id="SYN-FF-01",
        station_id="SYN-STN-01",
        firefighter_row=32,
        firefighter_col=37,  # 500 m East (downwind)
        wind=WindInfo(wind_speed_mps=10.0, wind_direction_deg=270.0),
    )
    upwind_req = FirefighterExposureRequest(
        incident_id="SYN-INC-001",
        simulation_step=3,
        fire_grid=grid,
        predicted_threatened_cells=[(32, 35), (32, 36)],
        firefighter_id="SYN-FF-02",
        station_id="SYN-STN-01",
        firefighter_row=32,
        firefighter_col=27,  # 500 m West (upwind)
        wind=WindInfo(wind_speed_mps=10.0, wind_direction_deg=270.0),
    )

    down_res = engine.assess(downwind_req)
    up_res = engine.assess(upwind_req)

    assert down_res.nearest_active_fire_distance_m == pytest.approx(500.0)
    assert down_res.is_downwind_of_fire is True
    assert up_res.is_downwind_of_fire is False
    assert down_res.exposure_severity == ExposureSeverity.HIGH
    assert up_res.exposure_severity == ExposureSeverity.MODERATE
    assert down_res.heuristic_score > up_res.heuristic_score
    assert down_res.is_calibrated_probability is False
    assert down_res.score_type == "HEURISTIC_RULE_BASED"
    assert down_res.assessment_completeness == "COMPLETE"
    assert down_res.missing_data == []


def test_firefighter_inside_active_fire_cell():
    engine = FirefighterExposureEngine()
    grid = _synthetic_grid(burning=[(20, 20)])
    req = FirefighterExposureRequest(
        incident_id="SYN-INC-002",
        simulation_step=1,
        fire_grid=grid,
        predicted_threatened_cells=[],
        firefighter_id="SYN-FF-03",
        firefighter_row=20,
        firefighter_col=20,
    )
    res = engine.assess(req)
    assert res.in_active_fire is True
    assert res.nearest_active_fire_distance_m == 0.0
    assert res.exposure_severity == ExposureSeverity.CRITICAL
    assert "FIREFIGHTER_IN_ACTIVE_FIRE" in res.reason_codes


def test_firefighter_inside_predicted_threat_cell():
    engine = FirefighterExposureEngine()
    grid = _synthetic_grid(burning=[(30, 30)])
    req = FirefighterExposureRequest(
        incident_id="SYN-INC-003",
        simulation_step=2,
        fire_grid=grid,
        predicted_threatened_cells=[(30, 34), (30, 35)],
        firefighter_id="SYN-FF-04",
        station_id="SYN-STN-02",
        firefighter_row=30,
        firefighter_col=35,  # 500 m away, inside predicted threat zone
        wind=WindInfo(wind_speed_mps=3.0, wind_direction_deg=270.0),
    )
    res = engine.assess(req)
    assert res.in_active_fire is False
    assert res.intersects_predicted_threat is True
    assert res.predicted_threat_status == "AVAILABLE"
    assert res.exposure_severity in {ExposureSeverity.HIGH, ExposureSeverity.CRITICAL}
    assert "INTERSECTS_PREDICTED_THREAT" in res.reason_codes


def test_missing_predicted_spread_vs_empty_threat_zone():
    engine = FirefighterExposureEngine()
    grid = _synthetic_grid(burning=[(10, 10)])

    missing_req = FirefighterExposureRequest(
        incident_id="SYN-INC-004",
        simulation_step=1,
        fire_grid=grid,
        predicted_threatened_cells=None,
        firefighter_id="SYN-FF-05",
        station_id="SYN-STN-03",
        firefighter_row=10,
        firefighter_col=20,
        wind=WindInfo(wind_speed_mps=2.0, wind_direction_deg=0.0),
    )
    empty_req = FirefighterExposureRequest(
        incident_id="SYN-INC-004",
        simulation_step=1,
        fire_grid=grid,
        predicted_threatened_cells=[],
        firefighter_id="SYN-FF-05",
        station_id="SYN-STN-03",
        firefighter_row=10,
        firefighter_col=20,
        wind=WindInfo(wind_speed_mps=2.0, wind_direction_deg=0.0),
    )

    missing_res = engine.assess(missing_req)
    empty_res = engine.assess(empty_req)

    assert missing_res.predicted_threat_status == "MISSING"
    assert missing_res.intersects_predicted_threat is None
    assert "predicted_threatened_cells" in missing_res.missing_data
    assert missing_res.assessment_completeness == "PARTIAL"
    assert "PREDICTED_SPREAD_UNAVAILABLE" in missing_res.reason_codes

    assert empty_res.predicted_threat_status == "EMPTY"
    assert empty_res.intersects_predicted_threat is False
    assert "predicted_threatened_cells" not in empty_res.missing_data
    assert empty_res.assessment_completeness == "COMPLETE"
    assert "PREDICTED_THREAT_ZONE_EMPTY" in empty_res.reason_codes


def test_deterministic_and_reproducible_exposure():
    engine = FirefighterExposureEngine()
    req = FirefighterExposureRequest(
        incident_id="SYN-INC-005",
        simulation_step=4,
        fire_grid=_synthetic_grid(burning=[(15, 15)], burned=[(14, 15)]),
        predicted_threatened_cells=[(15, 16), (15, 17)],
        firefighter_id="SYN-FF-06",
        station_id="SYN-STN-04",
        firefighter_row=15,
        firefighter_col=18,
        wind=WindInfo(wind_speed_mps=6.0, wind_direction_deg=270.0),
    )
    res_1 = engine.assess(req)
    res_2 = engine.assess(req)
    assert res_1.model_dump() == res_2.model_dump()


def test_invalid_coordinates_and_dimensions_rejected():
    valid_grid = _synthetic_grid()

    # Invalid firefighter coordinates
    with pytest.raises(ValidationError):
        FirefighterExposureRequest(
            incident_id="SYN-ERR",
            simulation_step=0,
            fire_grid=valid_grid,
            firefighter_id="FF",
            firefighter_row=64,
            firefighter_col=0,
        )

    # Invalid predicted threat coordinate
    with pytest.raises(ValidationError):
        FirefighterExposureRequest(
            incident_id="SYN-ERR",
            simulation_step=0,
            fire_grid=valid_grid,
            predicted_threatened_cells=[(-1, 5)],
            firefighter_id="FF",
            firefighter_row=10,
            firefighter_col=10,
        )

    # Invalid grid dimensions (32x32 instead of 64x64)
    with pytest.raises(ValidationError):
        FirefighterExposureRequest(
            incident_id="SYN-ERR",
            simulation_step=0,
            fire_grid=[[0] * 32 for _ in range(32)],
            firefighter_id="FF",
            firefighter_row=10,
            firefighter_col=10,
        )


def test_exposure_api_success_and_validation_responses():
    payload = {
        "incident_id": "SYN-API-001",
        "simulation_step": 2,
        "fire_grid": _synthetic_grid(burning=[(32, 32)]),
        "predicted_threatened_cells": [[32, 33], [32, 34]],
        "firefighter_id": "SYN-FF-API",
        "station_id": "SYN-STN-API",
        "firefighter_row": 32,
        "firefighter_col": 34,
        "wind": {"wind_speed_mps": 7.5, "wind_direction_deg": 270.0},
    }
    resp = client.post("/api/fire/exposure/assess", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["data"]["exposure_severity"] == "CRITICAL"
    assert body["data"]["intersects_predicted_threat"] is True
    assert body["meta"]["model"] == "firefighter-exposure-heuristic-v1"

    bad_payload = dict(payload)
    bad_payload["firefighter_row"] = 99
    bad_resp = client.post("/api/fire/exposure/assess", json=bad_payload)
    assert bad_resp.status_code == 422
    assert bad_resp.json()["ok"] is False
    assert bad_resp.json()["error"]["code"] == "VALIDATION_ERROR"
