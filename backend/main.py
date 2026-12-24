"""
The Fireline — Main FastAPI Backend API (port 8000).

Architecture:
    AI/ML Service (port 8001) -> Main FastAPI Backend (port 8000) -> React Frontend

Preserves existing wildlife observation endpoints (/health, /api/observations)
and provides full contract-compliant Fireline simulation, AI integration,
multi-agent coordination, alert/dispatch, regional impact, and evaluation APIs.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.config.settings import AI_SERVICE_URL
from backend.data.preprocessing import detect_organiser_datasets, preprocess_dataset_file
from backend.db_manager import get_all_observations
from backend.services.adaption_client import get_adaption_status
from backend.services.blackout import (
    SensorPacket,
    build_synthetic_calibration_stream,
    reconstruct_blackout_state,
)
from backend.services.blackout_official import (
    OFFICIAL_EVAL_REPORT_PATH,
    evaluate_official_checkpoint,
    official_zip_available,
)
from backend.schemas.simulation import (
    AcknowledgeAlertRequest,
    AllocateRequest,
    ApproveDispatchRequest,
    CreateDispatchRequest,
    CreateSimulationRequest,
    IgniteCellRequest,
    PreprocessDatasetRequest,
    RegisterStationRequest,
    RegisterUnitRequest,
    RunEvaluationRequest,
    StepSimulationRequest,
    UpdateRecommendationStatusRequest,
)
from backend.services.orchestrator import SimulationOrchestrator


# ---------------------------------------------------------------------------
# FastAPI Application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="CatalystCoders — The Fireline Backend API",
    description=(
        "Autonomous Wildfire Simulation & Containment Intelligence API "
        "for Ooty Hacks 2026 (Mission 01 — The Fireline)."
    ),
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = SimulationOrchestrator()


# ---------------------------------------------------------------------------
# Health & System Status
# ---------------------------------------------------------------------------

@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "backend",
        "ai_service_url": AI_SERVICE_URL,
    }


@app.get("/api/system/status")
def system_status():
    ai_health = orchestrator.ai_client.check_health()
    dataset_status = detect_organiser_datasets()
    return {
        "ok": True,
        "data": {
            "backend": "ok",
            "offline_simulation_ready": True,
            "ai_service": ai_health,
            "dataset_status": dataset_status,
            "active_simulations": len(orchestrator.sessions),
        },
    }


# ---------------------------------------------------------------------------
# Existing Wildlife Prototype Endpoint (PRESERVED)
# ---------------------------------------------------------------------------

@app.get("/api/observations")
def get_observations():
    try:
        observations = get_all_observations()
        return {
            "ok": True,
            "data": observations,
            "meta": {"count": len(observations)},
        }
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve observations: {str(error)}",
        )


# ---------------------------------------------------------------------------
# Dataset Audit & Preprocessing
# ---------------------------------------------------------------------------

@app.get("/api/datasets/status")
def get_dataset_status():
    return {"ok": True, "data": detect_organiser_datasets()}


@app.post("/api/datasets/preprocess")
def preprocess_dataset(request: PreprocessDatasetRequest):
    result = preprocess_dataset_file(
        request.file_path,
        wind_speed_unit=request.wind_speed_unit,
        moisture_unit=request.moisture_unit,
        vegetation_unit=request.vegetation_unit,
        slope_unit=request.slope_unit,
        crs=request.crs,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "Preprocessing failed"))
    return {"ok": True, "data": result["report"]}


# ---------------------------------------------------------------------------
# Simulations — Core Lifecycle
# ---------------------------------------------------------------------------

@app.get("/api/simulations")
def list_simulations():
    items = orchestrator.list_simulations()
    return {"ok": True, "data": items, "meta": {"count": len(items)}}


@app.post("/api/simulations", status_code=201)
def create_simulation(request: CreateSimulationRequest):
    try:
        initial_ignition = (
            (request.initial_ignition_row, request.initial_ignition_col)
            if request.initial_ignition_row is not None
            and request.initial_ignition_col is not None
            else None
        )
        data = orchestrator.create_simulation(
            request.simulation_id,
            seed=request.seed,
            scenario_name=request.scenario_name,
            wind_speed=request.wind_speed,
            wind_direction_degrees=request.wind_direction_degrees,
            moisture_base=request.moisture_base,
            vegetation_base=request.vegetation_base,
            initial_ignition=initial_ignition,
            load_demo_assets=request.load_demo_assets,
        )
        return data
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


# Legacy single-simulation convenience aliases (kept ahead of /{simulation_id})
@app.post("/api/simulations/ignite")
def legacy_ignite_cell(request: IgniteCellRequest):
    if orchestrator.last_simulation_id is None:
        raise HTTPException(status_code=400, detail="Create a simulation first")
    try:
        res = orchestrator.ignite_cell(orchestrator.last_simulation_id, request.row, request.col)
        return {"ok": True, "data": res["fire_metrics"]}
    except (ValueError, KeyError) as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/simulations/start")
def legacy_start_simulation():
    if orchestrator.last_simulation_id is None:
        raise HTTPException(status_code=400, detail="Create a simulation first")
    try:
        return orchestrator.start_simulation(orchestrator.last_simulation_id)
    except (ValueError, KeyError) as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/simulations/step")
def legacy_advance_simulation():
    if orchestrator.last_simulation_id is None:
        raise HTTPException(status_code=400, detail="Create a simulation first")
    try:
        return orchestrator.advance_step(orchestrator.last_simulation_id)
    except (ValueError, KeyError) as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/simulations/pause")
def legacy_pause_simulation():
    if orchestrator.last_simulation_id is None:
        raise HTTPException(status_code=400, detail="Create a simulation first")
    try:
        return orchestrator.pause_simulation(orchestrator.last_simulation_id)
    except (ValueError, KeyError) as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/api/simulations/status")
def legacy_get_simulation_status():
    if orchestrator.last_simulation_id is None:
        raise HTTPException(status_code=404, detail="No active simulation")
    try:
        return orchestrator.get_simulation(orchestrator.last_simulation_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


# Contract-compliant per-ID endpoints
@app.get("/api/simulations/{simulation_id}")
def get_simulation(simulation_id: str):
    try:
        return orchestrator.get_simulation(simulation_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/api/simulations/{simulation_id}/start")
def start_simulation(simulation_id: str):
    try:
        return orchestrator.start_simulation(simulation_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/simulations/{simulation_id}/pause")
def pause_simulation(simulation_id: str):
    try:
        return orchestrator.pause_simulation(simulation_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/api/simulations/{simulation_id}/reset")
def reset_simulation(simulation_id: str):
    try:
        return orchestrator.reset_simulation(simulation_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/api/simulations/{simulation_id}/step")
def step_simulation(
    simulation_id: str,
    request: StepSimulationRequest = Body(default=StepSimulationRequest()),
):
    try:
        return orchestrator.advance_step(
            simulation_id,
            auto_respond=request.auto_respond,
            allow_auto_start=request.allow_auto_start,
            refresh_ai=request.refresh_ai,
        )
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/simulations/{simulation_id}/ignite")
def ignite_cell(simulation_id: str, request: IgniteCellRequest):
    try:
        return {"ok": True, "data": orchestrator.ignite_cell(simulation_id, request.row, request.col)}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/api/simulations/{simulation_id}/grid")
def get_grid(simulation_id: str):
    try:
        return orchestrator.get_grid_snapshot(simulation_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.get("/api/simulations/{simulation_id}/metrics")
def get_metrics(simulation_id: str):
    try:
        return orchestrator.get_metrics(simulation_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.get("/api/simulations/{simulation_id}/units")
def get_units(simulation_id: str):
    try:
        units = orchestrator.get_units(simulation_id)
        return {"ok": True, "data": units, "meta": {"count": len(units)}}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/api/simulations/{simulation_id}/units", status_code=201)
def register_unit(simulation_id: str, request: RegisterUnitRequest):
    try:
        unit = orchestrator.register_unit(simulation_id, request.model_dump())
        return {"ok": True, "data": unit}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/simulations/{simulation_id}/allocate")
def allocate_resources(
    simulation_id: str,
    request: AllocateRequest = Body(default=AllocateRequest()),
):
    try:
        return {"ok": True, "data": orchestrator.allocate_resources(simulation_id, request.strategy)}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.get("/api/simulations/{simulation_id}/predictions")
def get_predictions(
    simulation_id: str,
    horizon_steps: int = Query(default=2, ge=1, le=6),
):
    try:
        return orchestrator.fetch_predictions(simulation_id, horizon_steps=horizon_steps)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


# ---------------------------------------------------------------------------
# Innovation Feature 1 — Alerts, Stations & Multi-Station Dispatch
# ---------------------------------------------------------------------------

@app.get("/api/simulations/{simulation_id}/alerts")
def list_alerts(simulation_id: str, severity: Optional[str] = Query(default=None)):
    try:
        session = orchestrator._get(simulation_id)
        alerts = session.alert_dispatch.list_alerts(severity=severity)
        return {
            "ok": True,
            "data": alerts,
            "meta": {"count": len(alerts), "thresholds": session.alert_dispatch.get_thresholds()},
        }
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/api/simulations/{simulation_id}/alerts/evaluate")
def evaluate_alerts(simulation_id: str):
    try:
        session = orchestrator._get(simulation_id)
        risk_grid, source, _ = orchestrator._active_risk_grid(session)
        result = session.alert_dispatch.evaluate_firefighter_alerts(
            risk_grid=risk_grid,
            prediction_source=source,
        )
        for alert in result["new_alerts"]:
            orchestrator.db.save_alert(simulation_id, alert)
        return {"ok": True, "data": result}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/api/simulations/{simulation_id}/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    simulation_id: str,
    alert_id: str,
    request: AcknowledgeAlertRequest = Body(default=AcknowledgeAlertRequest()),
):
    try:
        session = orchestrator._get(simulation_id)
        alert = session.alert_dispatch.acknowledge_alert(alert_id, request.acknowledged_by)
        orchestrator.db.save_alert(simulation_id, alert)
        return {"ok": True, "data": alert}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.get("/api/simulations/{simulation_id}/stations")
def list_stations(simulation_id: str):
    try:
        session = orchestrator._get(simulation_id)
        stations = session.alert_dispatch.list_stations()
        return {"ok": True, "data": stations, "meta": {"count": len(stations)}}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/api/simulations/{simulation_id}/stations", status_code=201)
def register_station(simulation_id: str, request: RegisterStationRequest):
    try:
        session = orchestrator._get(simulation_id)
        st = session.alert_dispatch.register_station(**request.model_dump())
        d = st.to_dict()
        orchestrator.db.upsert_station(simulation_id, d)
        return {"ok": True, "data": d}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/api/simulations/{simulation_id}/dispatch")
def list_dispatch_plans(simulation_id: str):
    try:
        session = orchestrator._get(simulation_id)
        plans = session.alert_dispatch.list_dispatch_plans()
        return {"ok": True, "data": plans, "meta": {"count": len(plans)}}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/api/simulations/{simulation_id}/dispatch", status_code=201)
def create_dispatch_plan(simulation_id: str, request: CreateDispatchRequest):
    try:
        session = orchestrator._get(simulation_id)
        plan = session.alert_dispatch.create_dispatch_plan(**request.model_dump())
        orchestrator.db.save_dispatch_plan(simulation_id, plan)
        return {"ok": True, "data": plan}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/simulations/{simulation_id}/dispatch/{dispatch_id}/approve")
def approve_dispatch_plan(
    simulation_id: str,
    dispatch_id: str,
    request: ApproveDispatchRequest = Body(default=ApproveDispatchRequest()),
):
    try:
        session = orchestrator._get(simulation_id)
        plan = session.alert_dispatch.approve_dispatch_plan(
            dispatch_id,
            approved_by=request.approved_by,
            decision=request.decision,
        )
        orchestrator.db.save_dispatch_plan(simulation_id, plan)
        for st in session.alert_dispatch.list_stations():
            orchestrator.db.upsert_station(simulation_id, st)
        return {"ok": True, "data": plan}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


# ---------------------------------------------------------------------------
# Innovation Feature 2 — Regional Impact & Emergency Recommendations
# ---------------------------------------------------------------------------

@app.get("/api/simulations/{simulation_id}/impact")
def get_regional_impact(simulation_id: str):
    try:
        session = orchestrator._get(simulation_id)
        if session.impact_engine.latest_assessment is None:
            risk_grid, source, spread_dir = orchestrator._active_risk_grid(session)
            assessment = session.impact_engine.assess(
                risk_grid=risk_grid,
                prediction_source=source,
                spread_direction=spread_dir,
            )
            orchestrator.db.save_regional_impact(simulation_id, assessment)
        return {"ok": True, "data": session.impact_engine.latest_assessment}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/api/simulations/{simulation_id}/impact/assess")
def trigger_regional_impact_assessment(simulation_id: str):
    try:
        session = orchestrator._get(simulation_id)
        risk_grid, source, spread_dir = orchestrator._active_risk_grid(session)
        assessment = session.impact_engine.assess(
            risk_grid=risk_grid,
            prediction_source=source,
            spread_direction=spread_dir,
        )
        orchestrator.db.save_regional_impact(simulation_id, assessment)
        for rec in assessment["recommendations"]:
            orchestrator.db.save_recommendation(simulation_id, rec)
        return {"ok": True, "data": assessment}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.get("/api/simulations/{simulation_id}/recommendations")
def list_recommendations(simulation_id: str):
    try:
        session = orchestrator._get(simulation_id)
        recs = session.impact_engine.list_recommendations()
        return {"ok": True, "data": recs, "meta": {"count": len(recs)}}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/api/simulations/{simulation_id}/recommendations/{action_id}/status")
def update_recommendation_status(
    simulation_id: str,
    action_id: str,
    request: UpdateRecommendationStatusRequest,
):
    try:
        session = orchestrator._get(simulation_id)
        rec = session.impact_engine.update_recommendation_status(
            action_id, request.status, request.updated_by
        )
        orchestrator.db.save_recommendation(simulation_id, rec)
        return {"ok": True, "data": rec}
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


# ---------------------------------------------------------------------------
# Baseline vs Optimised Evaluation
# ---------------------------------------------------------------------------

@app.post("/api/evaluations/run")
def run_evaluation(
    request: RunEvaluationRequest = Body(default=RunEvaluationRequest()),
):
    try:
        result = orchestrator.run_evaluation(request.model_dump())
        return {"ok": True, "data": result}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/api/evaluations")
def list_evaluations(limit: int = Query(default=20, ge=1, le=100)):
    items = orchestrator.db.list_evaluations(limit=limit)
    return {"ok": True, "data": items, "meta": {"count": len(items)}}


# ---------------------------------------------------------------------------
# THE BLACKOUT — Partial-Observability Reconstruction & Forecasts
# ---------------------------------------------------------------------------

@app.get("/api/blackout/status")
def blackout_status():
    has_official = official_zip_available()
    ds_state = "available_official" if has_official else "not_found_locally"
    return {
        "ok": True,
        "data": {
            "mode": "ready",
            "official_archive_present": has_official,
            "official_checkpoints": [18, 30, 42, 54, 66] if has_official else [],
            "supplied_datasets": {
                "CAL01": ds_state,
                "BLIND01": ds_state,
                "BLIND02": ds_state,
            },
            "synthetic_calibration_available": True,
            "strict_temporal_filter": "available_step <= current_step",
            "horizons_minutes": [30, 60],
        },
    }


SUPPORTED_OFFICIAL_BLACKOUT_SCENARIOS = frozenset({"CAL01", "BLIND01", "BLIND02"})


@app.get("/api/blackout/official/run")
def blackout_official_run(
    scenario: str = Query(default="CAL01"),
    step: int = Query(default=18, ge=0, le=72),
):
    normalized_scenario = scenario.strip().upper()
    if normalized_scenario not in SUPPORTED_OFFICIAL_BLACKOUT_SCENARIOS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unknown scenario_id: {normalized_scenario}. "
                f"Supported scenarios: {', '.join(sorted(SUPPORTED_OFFICIAL_BLACKOUT_SCENARIOS))}"
            ),
        )
    if not official_zip_available():
        raise HTTPException(status_code=404, detail="Official BLACKOUT dataset archive not found locally")
    try:
        result = evaluate_official_checkpoint(normalized_scenario, step)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "data": result}


@app.get("/api/blackout/official/summary")
def blackout_official_summary():
    if not OFFICIAL_EVAL_REPORT_PATH.is_file():
        return {"ok": True, "available": False, "data": None}
    try:
        payload = json.loads(OFFICIAL_EVAL_REPORT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"ok": True, "available": False, "data": None}
    return {"ok": True, "available": True, "data": payload}


@app.get("/api/blackout/demo")
def blackout_demo(step: int = Query(default=4, ge=0, le=24)):
    packets = build_synthetic_calibration_stream()
    result = reconstruct_blackout_state(
        packets=packets,
        current_step=step,
        units=[
            {"unit_id": "FF-01", "row": 27, "col": 27, "status": "available", "cooldown_remaining": 0},
            {"unit_id": "FF-02", "row": 32, "col": 32, "status": "available", "cooldown_remaining": 0},
        ],
        dataset_label="SYNTHETIC_DEMO_BLACKOUT",
    )
    return {"ok": True, "data": result}


@app.post("/api/blackout/reconstruct")
def blackout_reconstruct(payload: dict = Body(...)):
    current_step = payload.get("current_step", 0)
    if not isinstance(current_step, int) or isinstance(current_step, bool) or current_step < 0:
        raise HTTPException(status_code=400, detail="current_step must be a non-negative integer")
    raw_packets = payload.get("packets", [])
    if not isinstance(raw_packets, list):
        raise HTTPException(status_code=400, detail="packets must be a list")
    packets: list[SensorPacket] = []
    for item in raw_packets:
        if not isinstance(item, dict):
            continue
        try:
            packets.append(
                SensorPacket(
                    packet_id=str(item["packet_id"]),
                    sensor_id=str(item["sensor_id"]),
                    row=int(item["row"]),
                    col=int(item["col"]),
                    event_step=int(item["event_step"]),
                    available_step=int(item["available_step"]),
                    reported_state=str(item["reported_state"]),
                    confidence=float(item["confidence"]),
                    temperature_c=float(item["temperature_c"]) if item.get("temperature_c") is not None else None,
                    humidity_pct=float(item["humidity_pct"]) if item.get("humidity_pct") is not None else None,
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid sensor packet: {exc}")
    result = reconstruct_blackout_state(
        packets=packets,
        current_step=current_step,
        units=payload.get("units") if isinstance(payload.get("units"), list) else None,
        wind_speed_mps=float(payload.get("wind_speed_mps", 5.0)),
        wind_direction_deg=float(payload.get("wind_direction_deg", 90.0)),
        dataset_label=str(payload.get("dataset_label", "CUSTOM_PACKET_STREAM")),
    )
    return {"ok": True, "data": result}


# ---------------------------------------------------------------------------
# Adaption AI — Honest Integration & Offline Cache Status
# ---------------------------------------------------------------------------

@app.get("/api/adaption/status")
def adaption_status():
    return {"ok": True, "data": get_adaption_status()}


# ---------------------------------------------------------------------------
# Wildfire Intensity ML Model Evaluation (Read-Only)
# ---------------------------------------------------------------------------

_INTENSITY_EVAL_PATH = Path(__file__).resolve().parent.parent / "data" / "models" / "wildfire_intensity_eval.json"
_DATASET_REPORT_PATH = Path(__file__).resolve().parent.parent / "data" / "models" / "dataset_engineering_report.json"
_MODEL_V2_PATH = Path(__file__).resolve().parent.parent / "data" / "models" / "fireline_intensity_v2.joblib"
_MODEL_V2_CACHE: dict | None = None


def _load_model_v2() -> dict | None:
    global _MODEL_V2_CACHE
    if _MODEL_V2_CACHE is not None:
        return _MODEL_V2_CACHE
    if not _MODEL_V2_PATH.is_file():
        return None
    import joblib

    _MODEL_V2_CACHE = joblib.load(_MODEL_V2_PATH)
    return _MODEL_V2_CACHE


@app.get("/api/models/intensity-evaluation")
def get_intensity_model_evaluation():
    if not _INTENSITY_EVAL_PATH.is_file():
        return {"ok": True, "available": False, "data": None}
    try:
        payload = json.loads(_INTENSITY_EVAL_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"ok": True, "available": False, "data": None}
    if not isinstance(payload, dict):
        return {"ok": True, "available": False, "data": None}
    return {"ok": True, "available": True, "data": payload}


@app.get("/api/models/dataset-report")
def get_dataset_engineering_report():
    if not _DATASET_REPORT_PATH.is_file():
        return {"ok": True, "available": False, "data": None}
    try:
        payload = json.loads(_DATASET_REPORT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"ok": True, "available": False, "data": None}
    if not isinstance(payload, dict):
        return {"ok": True, "available": False, "data": None}
    return {"ok": True, "available": True, "data": payload}


@app.post("/api/models/predict-intensity")
def predict_wildfire_intensity(payload: dict = Body(...)):
    import math
    import time

    import pandas as pd

    bundle = _load_model_v2()
    if bundle is None:
        raise HTTPException(status_code=503, detail="FIRELINE v2 intensity model artifact unavailable")

    required_num = ("temp_max_c", "wind_max_kmh", "precip_mm", "humidity_pct", "brightness_k", "month")
    for field in required_num:
        if field not in payload or payload[field] is None:
            raise HTTPException(status_code=400, detail=f"Missing required numeric field: {field}")
        try:
            val = float(payload[field])
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail=f"Field '{field}' must be numeric")
        if not math.isfinite(val):
            raise HTTPException(status_code=400, detail=f"Field '{field}' must be finite")

    temp = max(-30.0, min(60.0, float(payload["temp_max_c"])))
    hum = max(1.0, min(100.0, float(payload["humidity_pct"])))
    wind = max(0.0, min(150.0, float(payload["wind_max_kmh"])))
    precip = max(0.0, float(payload["precip_mm"]))
    month = max(1.0, min(12.0, float(payload["month"])))
    es = 0.6108 * math.exp((17.27 * temp) / (temp + 237.3))
    vpd = es * (1.0 - hum / 100.0)

    row = {
        "temp_max_c": temp,
        "wind_max_kmh": wind,
        "precip_mm": precip,
        "humidity_pct": hum,
        "brightness_k": float(payload["brightness_k"]),
        "vpd_kpa": vpd,
        "temp_humidity_ratio": temp / hum,
        "wind_vpd_interaction": wind * vpd,
        "dryness_index": vpd / (1.0 + precip),
        "month_sin": math.sin(2.0 * math.pi * month / 12.0),
        "month_cos": math.cos(2.0 * math.pi * month / 12.0),
        "region": str(payload.get("region", "South_Asia")),
        "fire_type": str(payload.get("fire_type", "vegetation")),
        "season": str(payload.get("season", "Summer")),
        "daynight": str(payload.get("daynight", "D")),
        "confidence": str(payload.get("confidence", "nominal")),
    }
    cols = bundle["numeric_features"] + bundle["categorical_features"]
    X = pd.DataFrame([row])[cols]

    t0 = time.perf_counter()
    pipe = bundle["pipeline"]
    probs = pipe.predict_proba(X)[0]
    infer_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    classes = list(pipe.named_steps["clf"].classes_)
    prob_map = {str(c): round(float(p), 4) for c, p in zip(classes, probs)}
    pred_label = max(prob_map, key=prob_map.get)
    weights = {"Low": 0.25, "Moderate": 0.5, "High": 0.75, "Extreme": 1.0}
    risk_score = round(sum(prob_map.get(k, 0.0) * w for k, w in weights.items()), 4)

    return {
        "ok": True,
        "data": {
            "predicted_intensity": pred_label,
            "probabilities": prob_map,
            "risk_score": risk_score,
            "model_version": bundle["model_version"],
            "model_name": bundle["model_name"],
            "inference_ms": infer_ms,
            "frp_mw_excluded": True,
            "provenance": "fireline_v2_trained_model",
        },
    }


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("BACKEND_PORT", "8000"))
    uvicorn.run("backend.main:app", host="0.0.0.0", port=port, reload=True)
