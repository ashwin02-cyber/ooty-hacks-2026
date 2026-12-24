"""Tests for official PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip loader & endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.main import app
from backend.services.blackout_official import (
    OFFICIAL_ZIP_PATH,
    evaluate_official_checkpoint,
)

client = TestClient(app)


def test_official_status_reports_available_datasets():
    resp = client.get("/api/blackout/status")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["official_archive_present"] is True
    assert data["official_checkpoints"] == [18, 30, 42, 54, 66]
    assert data["supplied_datasets"] == {
        "CAL01": "available_official",
        "BLIND01": "available_official",
        "BLIND02": "available_official",
    }


def test_official_cal01_scores_against_calibration_truth_and_blocks_future_packets():
    res = evaluate_official_checkpoint("CAL01", 18, zip_path=OFFICIAL_ZIP_PATH)
    assert res["is_official_dataset"] is True
    assert res["is_synthetic_benchmark"] is False
    assert res["split"] == "calibration"
    assert res["temporal_filter"]["future_packets_blocked"] > 10000
    assert res["temporal_filter"]["duplicate_packets_ignored"] > 0
    assert res["temporal_filter"]["implausible_packets_rejected"] > 0
    assert res["calibration_metrics"]["truth_available"] is True
    assert res["calibration_metrics"]["truth_rows_evaluated"] == 4096
    assert 0.0 <= res["calibration_metrics"]["affected_now"]["brier_score"] <= 1.0


def test_official_blind01_and_blind02_keep_truth_labels_held_out():
    for sc in ("BLIND01", "BLIND02"):
        resp = client.get(f"/api/blackout/official/run?scenario={sc}&step=30")
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["scenario_id"] == sc
        assert data["split"] == "blind"
        assert data["calibration_metrics"]["truth_available"] is False
        assert data["probability_grids"]["rows"] == 64
        assert data["probability_grids"]["cols"] == 64


def test_official_endpoint_rejects_invalid_scenario_or_checkpoint():
    bad_sc = client.get("/api/blackout/official/run?scenario=NOPE&step=18")
    assert bad_sc.status_code == 400
    bad_step = client.get("/api/blackout/official/run?scenario=CAL01&step=19")
    assert bad_step.status_code == 400
