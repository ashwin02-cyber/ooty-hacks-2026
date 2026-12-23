"""Tests for the read-only wildfire intensity model evaluation endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend import main as backend_main

client = TestClient(backend_main.app)


def test_intensity_model_evaluation_returns_verified_comparison():
    response = client.get("/api/models/intensity-evaluation")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["available"] is True
    data = body["data"]
    assert data["selected_model"] == "rf_balanced_subsample"
    assert data["frp_mw_excluded_to_avoid_target_leakage"] is True
    comparison = data.get("model_comparison", [])
    assert len(comparison) == 3
    model_names = {entry["model_name"] for entry in comparison}
    assert model_names == {
        "rf_baseline",
        "rf_balanced_subsample",
        "extra_trees_balanced",
    }


def test_intensity_model_evaluation_missing_file_returns_unavailable(monkeypatch, tmp_path):
    monkeypatch.setattr(backend_main, "_INTENSITY_EVAL_PATH", tmp_path / "missing.json")
    response = client.get("/api/models/intensity-evaluation")
    assert response.status_code == 200
    assert response.json() == {"ok": True, "available": False, "data": None}


def test_intensity_model_evaluation_corrupt_json_returns_unavailable(monkeypatch, tmp_path):
    bad_file = tmp_path / "bad.json"
    bad_file.write_text("{not-valid-json", encoding="utf-8")
    monkeypatch.setattr(backend_main, "_INTENSITY_EVAL_PATH", bad_file)
    response = client.get("/api/models/intensity-evaluation")
    assert response.status_code == 200
    assert response.json() == {"ok": True, "available": False, "data": None}
