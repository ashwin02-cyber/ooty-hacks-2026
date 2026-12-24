"""Tests for the read-only wildfire intensity model evaluation, dataset report, and v2 inference endpoints."""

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
    assert data["model_version"] == "2.0.0"
    assert data["selected_model"] == "rf_warm_start_finetuned"
    assert data["frp_mw_excluded_to_avoid_target_leakage"] is True
    comparison = data.get("model_comparison", [])
    assert len(comparison) == 5
    model_names = {entry["model_name"] for entry in comparison}
    assert model_names == {
        "rf_baseline",
        "rf_balanced_subsample",
        "extra_trees_balanced",
        "hist_gb_balanced",
        "rf_warm_start_finetuned",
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


def test_dataset_engineering_report_endpoint():
    response = client.get("/api/models/dataset-report")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["available"] is True
    assert body["data"]["real_dataset"]["cleaned_rows"] == 15500
    assert body["data"]["synthetic_dataset"]["rows"] == 2000
    assert body["data"]["synthetic_dataset"]["strictly_isolated_from_2025_holdout"] is True


def test_predict_intensity_v2_valid_and_invalid_inputs():
    resp = client.post(
        "/api/models/predict-intensity",
        json={
            "temp_max_c": 38.5,
            "wind_max_kmh": 34.0,
            "precip_mm": 0.0,
            "humidity_pct": 18.0,
            "brightness_k": 355.0,
            "month": 3,
            "region": "South_Asia",
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["predicted_intensity"] in {"Low", "Moderate", "High", "Extreme"}
    assert abs(sum(data["probabilities"].values()) - 1.0) < 0.01
    assert 0.0 <= data["risk_score"] <= 1.0
    assert data["model_version"] == "2.0.0"
    assert data["frp_mw_excluded"] is True

    bad = client.post("/api/models/predict-intensity", json={"temp_max_c": 30.0})
    assert bad.status_code == 400
