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
    return {
        "ok": True,
        "data": {
            "mode": "ready",
            "supplied_datasets": {
                "CAL01": "not_found_locally",
                "BLIND01": "not_found_locally",
                "BLIND02": "not_found_locally",
            },
            "synthetic_calibration_available": True,
            "strict_temporal_filter": "available_step <= current_step",
            "horizons_minutes": [30, 60],
        },
    }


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


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("BACKEND_PORT", "8000"))
    uvicorn.run("backend.main:app", host="0.0.0.0", port=port, reload=True)
