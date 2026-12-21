"""
Unit & API tests for Mission 01 (The Fireline) Regional Impact Assessment Engine.

All grids, region polygons/cells, and asset flags in this file are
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
from engines.impact_engine import RegionalImpactEngine  # noqa: E402
from schemas.fire_assessment import (  # noqa: E402
    RegionalEnvironmentInfo,
    RegionalExposureClass,
    RegionalImpactRequest,
    RegionDefinition,
    RegionType,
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


def test_region_overlapping_burned_cells():
    engine = RegionalImpactEngine()
    grid = _synthetic_grid(burning=[(10, 11)], burned=[(10, 10)])
    req = RegionalImpactRequest(
        incident_id="SYN-IMP-001",
        simulation_step=5,
        fire_grid=grid,
        predicted_threatened_cells=[(10, 12)],
        regions=[
            RegionDefinition(
                region_id="SYN-REG-RES",
                region_type=RegionType.RESIDENTIAL,
                cells=[(10, 10), (10, 11), (10, 12), (10, 13)],
                asset_data={"synthetic_parcel_count": 4, "verified": True},
            )
        ],
        environment=RegionalEnvironmentInfo(
            wind=WindInfo(wind_speed_mps=5.0, wind_direction_deg=270.0)
        ),
    )

    res = engine.assess(req)
    reg = res.region_assessments[0]

    assert reg.already_affected_cells_count == 2
    assert reg.burned_cells_count == 1
    assert reg.burning_cells_count == 1
    assert reg.already_affected_area_ha == pytest.approx(2.0)
    assert reg.currently_threatened_cells_count == 1
    assert reg.unclassified_cells_count == 0
    assert reg.unthreatened_cells_count == 1
    assert reg.exposure_classification == RegionalExposureClass.EXTENSIVELY_AFFECTED
    assert reg.asset_assessment_complete is True
    assert res.assessment_completeness == "COMPLETE"


def test_region_overlapping_only_predicted_cells():
    engine = RegionalImpactEngine()
    grid = _synthetic_grid(burning=[(10, 10)])
    req = RegionalImpactRequest(
        incident_id="SYN-IMP-002",
        simulation_step=2,
        fire_grid=grid,
        predicted_threatened_cells=[(10, 11), (10, 12)],
        regions=[
            RegionDefinition(
                region_id="SYN-REG-INFRA",
                region_type=RegionType.INFRASTRUCTURE,
                cells=[(10, 12), (10, 13)],
                asset_data={"synthetic_corridor": True},
            )
        ],
    )

    res = engine.assess(req)
    reg = res.region_assessments[0]

    assert reg.already_affected_cells_count == 0
    assert reg.currently_threatened_cells_count == 1
    assert reg.exposure_classification == RegionalExposureClass.THREATENED
    assert "REGION_OVERLAPS_PREDICTED_THREAT" in reg.reason_codes
    assert any("not confirmed damage" in ev for ev in reg.supporting_evidence)


def test_region_with_no_overlap():
    engine = RegionalImpactEngine()
    grid = _synthetic_grid(burning=[(5, 5)])
    req = RegionalImpactRequest(
        incident_id="SYN-IMP-003",
        simulation_step=1,
        fire_grid=grid,
        predicted_threatened_cells=[],
        regions=[
            RegionDefinition(
                region_id="SYN-REG-ENV",
                region_type=RegionType.ENVIRONMENTAL,
                cells=[(50, 50), (50, 51)],
                asset_data={"synthetic_habitat_zone": "A"},
            )
        ],
    )

    res = engine.assess(req)
    reg = res.region_assessments[0]

    assert reg.already_affected_cells_count == 0
    assert reg.currently_threatened_cells_count == 0
    assert reg.unthreatened_cells_count == 2
    assert reg.exposure_classification == RegionalExposureClass.NONE
    assert "NO_FIRE_OR_THREAT_OVERLAP" in reg.reason_codes


def test_missing_predicted_spread_and_missing_regional_asset_data():
    engine = RegionalImpactEngine()
    grid = _synthetic_grid(burning=[(20, 20)])
    req = RegionalImpactRequest(
        incident_id="SYN-IMP-004",
        simulation_step=3,
        fire_grid=grid,
        predicted_threatened_cells=None,
        regions=[
            RegionDefinition(
                region_id="SYN-REG-OTHER",
                region_type=RegionType.OTHER,
                cells=[(20, 21), (20, 22)],
                asset_data=None,
            )
        ],
    )

    res = engine.assess(req)
    reg = res.region_assessments[0]

    assert res.predicted_threat_status == "MISSING"
    assert res.predicted_threatened_cells_count is None
    assert reg.already_affected_cells_count == 0
    assert reg.unclassified_cells_count == 2
    assert reg.exposure_classification == RegionalExposureClass.INDETERMINATE
    assert reg.asset_assessment_complete is False
    assert "ASSET_DATA_UNAVAILABLE" in reg.reason_codes
    assert "predicted_threatened_cells" in res.missing_data
    assert "regional_asset_data" in res.missing_data
    assert res.assessment_completeness == "INCOMPLETE"


def test_deterministic_and_reproducible_impact_assessment():
    engine = RegionalImpactEngine()
    req = RegionalImpactRequest(
        incident_id="SYN-IMP-005",
        simulation_step=4,
        fire_grid=_synthetic_grid(burning=[(30, 30)], burned=[(29, 30)]),
        predicted_threatened_cells=[(30, 31), (31, 31)],
        regions=[
            RegionDefinition(
                region_id="SYN-REG-1",
                region_type=RegionType.RESIDENTIAL,
                cells=[(29, 30), (30, 31), (32, 32)],
            )
        ],
    )
    assert engine.assess(req).model_dump() == engine.assess(req).model_dump()


def test_invalid_region_coords_and_grid_dimensions_rejected():
    valid_grid = _synthetic_grid()
    with pytest.raises(ValidationError):
        RegionalImpactRequest(
            incident_id="SYN-ERR",
            simulation_step=0,
            fire_grid=[[0] * 16 for _ in range(16)],
        )

    with pytest.raises(ValidationError):
        RegionDefinition(
            region_id="SYN-BAD-REG",
            region_type=RegionType.RESIDENTIAL,
            cells=[(64, 0)],
        )

    with pytest.raises(ValidationError):
        RegionalImpactRequest(
            incident_id="SYN-ERR",
            simulation_step=0,
            fire_grid=valid_grid,
            predicted_threatened_cells=[(0, -1)],
        )


def test_impact_api_success_and_validation_responses():
    payload = {
        "incident_id": "SYN-API-IMP-001",
        "simulation_step": 2,
        "fire_grid": _synthetic_grid(burned=[(12, 12)], burning=[(12, 13)]),
        "predicted_threatened_cells": [[12, 14]],
        "regions": [
            {
                "region_id": "SYN-ZONE-A",
                "region_type": "RESIDENTIAL",
                "cells": [[12, 12], [12, 14], [12, 15]],
            }
        ],
    }
    resp = client.post("/api/fire/impact/assess", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["meta"]["model"] == "regional-impact-evidence-v1"
    reg = body["data"]["region_assessments"][0]
    assert reg["already_affected_cells_count"] == 1
    assert reg["currently_threatened_cells_count"] == 1
    assert reg["exposure_classification"] == "PARTIALLY_AFFECTED"
    assert reg["asset_assessment_complete"] is False

    bad_payload = dict(payload)
    bad_payload["simulation_step"] = -1
    bad_resp = client.post("/api/fire/impact/assess", json=bad_payload)
    assert bad_resp.status_code == 422
    assert bad_resp.json()["ok"] is False
    assert bad_resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_demo_asset_metadata_remains_incomplete_and_unverified():
    engine = RegionalImpactEngine()
    grid = _synthetic_grid(burning=[(25, 25)])
    req = RegionalImpactRequest(
        incident_id="SYN-DEMO-META",
        simulation_step=1,
        fire_grid=grid,
        predicted_threatened_cells=[(25, 26)],
        regions=[
            RegionDefinition(
                region_id="ZONE-E-SETTLEMENT",
                region_type=RegionType.RESIDENTIAL,
                cells=[(25, 25), (25, 26)],
                asset_data={
                    "name": "East Slope Settlement Buffer (Demo)",
                    "is_demo_metadata": True,
                    "notes": "Synthetic demonstration zone label only.",
                },
            )
        ],
        environment=RegionalEnvironmentInfo(
            wind=WindInfo(wind_speed_mps=5.0, wind_direction_deg=260.0)
        ),
    )

    res = engine.assess(req)
    reg = res.region_assessments[0]

    assert reg.asset_assessment_complete is False
    assert "DEMO_ASSET_METADATA_UNVERIFIED" in reg.reason_codes
    assert any("demo" in ev.lower() for ev in reg.supporting_evidence)
    assert "regional_asset_data" in res.missing_data
    assert "verified_regional_asset_data" in res.missing_data
    assert any("demonstration" in lim.lower() for lim in res.limitations)
    assert res.assessment_completeness == "INCOMPLETE"


def test_descriptive_only_or_unverified_asset_data_is_incomplete():
    engine = RegionalImpactEngine()
    grid = _synthetic_grid(burning=[(10, 10)])
    req = RegionalImpactRequest(
        incident_id="SYN-DESC-ONLY",
        simulation_step=1,
        fire_grid=grid,
        predicted_threatened_cells=[],
        regions=[
            RegionDefinition(
                region_id="REG-DESC",
                region_type=RegionType.OTHER,
                cells=[(10, 10)],
                asset_data={"name": "Unnamed sector", "notes": "No counts provided"},
            ),
            RegionDefinition(
                region_id="REG-UNVERIFIED",
                region_type=RegionType.INFRASTRUCTURE,
                cells=[(11, 11)],
                asset_data={"substation_count": 1, "verified": False},
            ),
        ],
        environment=RegionalEnvironmentInfo(
            wind=WindInfo(wind_speed_mps=3.0, wind_direction_deg=180.0)
        ),
    )

    res = engine.assess(req)
    assert res.region_assessments[0].asset_assessment_complete is False
    assert "ASSET_DATA_UNAVAILABLE" in res.region_assessments[0].reason_codes
    assert res.region_assessments[1].asset_assessment_complete is False
    assert "UNVERIFIED_ASSET_DATA" in res.region_assessments[1].reason_codes
    assert res.assessment_completeness == "INCOMPLETE"
    assert "regional_asset_data" in res.missing_data


@pytest.mark.parametrize(
    "bad_asset_data",
    [
        {"population": None},
        {"buildings": ""},
        {"buildings": "   "},
        {"roads": []},
        {"assets": {}},
        {"population": 500, "buildings": None},
        {"population": 500, "roads": []},
        {"population": float("nan")},
        {"nested": {"count": None}},
    ],
)
def test_null_empty_or_non_finite_asset_values_are_incomplete(bad_asset_data):
    engine = RegionalImpactEngine()
    grid = _synthetic_grid(burning=[(10, 10)])
    req = RegionalImpactRequest(
        incident_id="SYN-NULL-ASSET",
        simulation_step=1,
        fire_grid=grid,
        predicted_threatened_cells=[],
        regions=[
            RegionDefinition(
                region_id="REG-BAD-ASSET",
                region_type=RegionType.RESIDENTIAL,
                cells=[(10, 10)],
                asset_data=bad_asset_data,
            )
        ],
        environment=RegionalEnvironmentInfo(
            wind=WindInfo(wind_speed_mps=4.0, wind_direction_deg=180.0)
        ),
    )

    res = engine.assess(req)
    reg = res.region_assessments[0]
    assert reg.asset_assessment_complete is False
    assert "ASSET_DATA_INCOMPLETE_VALUES" in reg.reason_codes
    assert res.assessment_completeness == "INCOMPLETE"
    assert "regional_asset_data" in res.missing_data
    assert any("null, empty, or non-finite" in lim.lower() for lim in res.limitations)


def test_verified_non_empty_asset_data_retains_completeness():
    engine = RegionalImpactEngine()
    grid = _synthetic_grid(burning=[(10, 10)])
    req = RegionalImpactRequest(
        incident_id="SYN-VERIFIED-ASSET",
        simulation_step=1,
        fire_grid=grid,
        predicted_threatened_cells=[],
        regions=[
            RegionDefinition(
                region_id="REG-VER",
                region_type=RegionType.RESIDENTIAL,
                cells=[(10, 10)],
                asset_data={"population": 120, "buildings": 18, "verified": True},
            )
        ],
        environment=RegionalEnvironmentInfo(
            wind=WindInfo(wind_speed_mps=4.0, wind_direction_deg=180.0)
        ),
    )

    res = engine.assess(req)
    assert res.region_assessments[0].asset_assessment_complete is True
    assert res.assessment_completeness == "COMPLETE"
    assert res.missing_data == []


@pytest.mark.parametrize(
    "case_name,asset_data",
    [
        ("missing_verified", {"population": 120, "buildings": 18}),
        ("verified_none", {"population": 120, "buildings": 18, "verified": None}),
        ("verified_false", {"population": 120, "buildings": 18, "verified": False}),
        ("verified_str_true", {"population": 120, "buildings": 18, "verified": "true"}),
        ("verified_int_1", {"population": 120, "buildings": 18, "verified": 1}),
        ("verified_int_0", {"population": 120, "buildings": 18, "verified": 0}),
    ],
)
def test_strict_boolean_verified_required_for_completeness(case_name, asset_data):
    engine = RegionalImpactEngine()
    grid = _synthetic_grid(burning=[(10, 10)])
    req = RegionalImpactRequest(
        incident_id=f"SYN-STRICT-{case_name}",
        simulation_step=1,
        fire_grid=grid,
        predicted_threatened_cells=[],
        regions=[
            RegionDefinition(
                region_id="REG-STRICT",
                region_type=RegionType.RESIDENTIAL,
                cells=[(10, 10)],
                asset_data=asset_data,
            )
        ],
        environment=RegionalEnvironmentInfo(
            wind=WindInfo(wind_speed_mps=4.0, wind_direction_deg=180.0)
        ),
    )

    res = engine.assess(req)
    reg = res.region_assessments[0]
    assert reg.asset_assessment_complete is False
    assert "UNVERIFIED_ASSET_DATA" in reg.reason_codes
    assert res.assessment_completeness == "INCOMPLETE"
    assert "regional_asset_data" in res.missing_data
    assert "verified_regional_asset_data" in res.missing_data
    assert any("unverified" in lim.lower() for lim in res.limitations)


@pytest.mark.parametrize(
    "asset_data,expected_reason",
    [
        ({"verified": True}, "ASSET_DATA_UNAVAILABLE"),
        ({"name": "Sector A", "verified": True}, "ASSET_DATA_UNAVAILABLE"),
        ({"population": None, "verified": True}, "ASSET_DATA_INCOMPLETE_VALUES"),
        ({"buildings": "", "verified": True}, "ASSET_DATA_INCOMPLETE_VALUES"),
        ({"roads": [], "verified": True}, "ASSET_DATA_INCOMPLETE_VALUES"),
        ({"population": 100, "buildings": None, "verified": True}, "ASSET_DATA_INCOMPLETE_VALUES"),
        (
            {"name": "Demo Zone", "is_demo_metadata": True, "population": 100, "verified": True},
            "DEMO_ASSET_METADATA_UNVERIFIED",
        ),
    ],
)
def test_verified_true_still_rejects_missing_empty_or_demo_assets(asset_data, expected_reason):
    engine = RegionalImpactEngine()
    grid = _synthetic_grid(burning=[(10, 10)])
    req = RegionalImpactRequest(
        incident_id="SYN-VER-EDGE",
        simulation_step=1,
        fire_grid=grid,
        predicted_threatened_cells=[],
        regions=[
            RegionDefinition(
                region_id="REG-EDGE",
                region_type=RegionType.RESIDENTIAL,
                cells=[(10, 10)],
                asset_data=asset_data,
            )
        ],
        environment=RegionalEnvironmentInfo(
            wind=WindInfo(wind_speed_mps=4.0, wind_direction_deg=180.0)
        ),
    )

    res = engine.assess(req)
    reg = res.region_assessments[0]
    assert reg.asset_assessment_complete is False
    assert expected_reason in reg.reason_codes
    assert res.assessment_completeness == "INCOMPLETE"
    assert "regional_asset_data" in res.missing_data
    if expected_reason == "DEMO_ASSET_METADATA_UNVERIFIED":
        assert "verified_regional_asset_data" in res.missing_data
        assert any("demonstration" in lim.lower() for lim in res.limitations)
