# The Fireline — Frontend Integration API Contract (Actual Implementation)

Generated directly from `backend/main.py`, `backend/schemas/simulation.py`, `backend/services/orchestrator.py`, `backend/services/ai_client.py`, and `ai-service/schemas/fire_assessment.py` / `responses.py` on branch `feature/fireline-integration` (Snapshot V5 approved).

- **Architecture invariant:** `AI Service (8001) → Main FastAPI Backend (8000) → React Frontend`. Frontend must **never** call port `8001` directly.
- **Conventions:** JSON `snake_case`, 64×64 grid (`4,096` cells), `100m × 100m` resolution (`1.0 ha/cell`), `10-minute` simulation interval.
- **Data source honesty:** No organiser-provided dataset is currently present; live simulations run synthetic demo terrain (`data_source: "synthetic_demo"`, `is_demo: true`).
- **Error response structure (FastAPI standard):** `{"detail": "<string>"}` for HTTP `400`/`404`/`500`; `{"detail": [...]}` for HTTP `422` Pydantic validation errors.

---

## 1. System, Health & Data Endpoints

| Method | Path | Status Codes | Notes |
|---|---|---|---|
| `GET` | `/health` | `200` | Implemented. Returns `{status, service, ai_service_url}`. |
| `GET` | `/api/system/status` | `200` | Implemented. Returns `{ok, data: {backend, offline_simulation_ready, ai_service, dataset_status, active_simulations}}`. |
| `GET` | `/api/observations` | `200`, `500` | Implemented (preserved wildlife prototype). Returns `{ok, data: [...], meta: {count}}`. |
| `GET` | `/api/datasets/status` | `200` | Implemented. Reports `organiser_dataset_present`, `searched_directories`, `found_files`, `status`. |
| `POST` | `/api/datasets/preprocess` | `200`, `400`, `422` | Implemented. Body: `{file_path (req), wind_speed_unit="m/s", moisture_unit="auto", vegetation_unit="auto", slope_unit="degrees", crs?}`. Returns `{ok, data: report}`. |

---

## 2. Simulation Lifecycle Endpoints

> **Persistence note:** Active `SimulationSession` instances are in-memory and lost on backend restart; persisted metadata, metrics history, alerts, dispatch plans, regional impacts, recommendations, and evaluations remain in SQLite (`backend/data/fireline.db`).

| Method | Path | Request Schema | Response Shape | Status Codes |
|---|---|---|---|---|
| `GET` | `/api/simulations` | — | `{ok, data: [SimulationStatus], meta: {count}}` | `200` |
| `POST` | `/api/simulations` | `CreateSimulationRequest`: `simulation_id` (req, 1–64 chars), `seed=42`, `scenario_name="demo_nilgiris_ridge"`, `wind_speed=9.5` (`0.0–50.0`), `wind_direction_degrees=80.0` (`0.0–360.0`), `moisture_base=0.24` (`0–1`), `vegetation_base=0.78` (`0–1`), `initial_ignition_row=30` (`0–63\|null`), `initial_ignition_col=24` (`0–63\|null`), `load_demo_assets=true` | `SimulationStatus` (`simulation_id`, `status`, `is_running`, `is_completed`, `current_step`, `elapsed_minutes`, `seed`, `scenario_name`, `data_source`, `is_demo`, `geography_note`, `grid`, `fire_metrics`, `team_status`, `alerts_count`, `unacknowledged_alerts`, `created_at`) | `201`, `400`, `422` |
| `GET` | `/api/simulations/{simulation_id}` | — | `SimulationStatus` | `200`, `404` |
| `POST` | `/api/simulations/{simulation_id}/start` | — | `SimulationStatus` | `200`, `400`, `404` |
| `POST` | `/api/simulations/{simulation_id}/pause` | — | `SimulationStatus` | `200`, `404` |
| `POST` | `/api/simulations/{simulation_id}/reset` | — | `SimulationStatus` | `200`, `404` |
| `POST` | `/api/simulations/{simulation_id}/ignite` | `IgniteCellRequest`: `row` (`0–63`), `col` (`0–63`) | `{ok, data: {simulation_id, row, col, fire_metrics}}` | `200`, `400`, `404`, `422` |
| `POST` | `/api/simulations/{simulation_id}/step` | `StepSimulationRequest` (optional body): `auto_respond=true`, `allow_auto_start=false`, `refresh_ai=false` | `{simulation_id, current_step, elapsed_minutes, is_running, is_completed, fire_metrics, changed_cells, allocation, new_alerts_count, overall_severity, prediction_source, ai_assessments}` *(see §3 below)* | `200`, `400`, `404`, `422` |

*Legacy single-simulation convenience aliases (implemented, avoid in new frontend code):* `POST /api/simulations/ignite`, `/start`, `/step`, `/pause`, `GET /api/simulations/status`.

---

## 3. Grid, Metrics & Supplementary AI Assessment Results

| Method | Path | Response Shape | Status Codes |
|---|---|---|---|
| `GET` | `/api/simulations/{simulation_id}/grid` | `{simulation_id, current_step, elapsed_minutes, prediction_source, data_source, is_demo, metadata: {rows, cols, cell_size_meters, crs, origin, geography_note, zones, ignition_points}, cells: [{row, col, fire_state, predicted_spread_probability, risk_level, elevation_m, slope_degrees, vegetation_density, moisture, wind_speed, wind_direction_degrees}]}` (4,096 cells) | `200`, `404` |
| `GET` | `/api/simulations/{simulation_id}/metrics` | `{simulation_id, current_step, elapsed_minutes, total_burning_cells, total_burned_cells, total_burned_area_hectares, total_unburned_cells, total_non_fuel_cells, peak_burning_cells, suppressed_cells, containment_time_minutes, resource_consumed, history, model_metadata}` | `200`, `404` |
| `GET` | `/api/simulations/{simulation_id}/predictions?horizon_steps=2` | **Provisional / pending trained model:** `{simulation_id, prediction_step, ai_service_available, status, error, source, predictions, meta, fetched_at}`. Currently backend calls `/predict/risk` while AI service exposes `POST /api/fire/predict` (`501 NOT_IMPLEMENTED`). | `200`, `404`, `422` |

### `ai_assessments` on `POST /api/simulations/{simulation_id}/step` *(Supplementary Only — Memory-Only)*
There is **no dedicated `GET` route** and no SQLite persistence for `ai_assessments` in the current approved scope; consume it from the `/step` response:

```json
{
  "ai_assessments": {
    "status": {
      "exposure": "available | partial | unavailable | error | not_applicable | not_run",
      "impact": "available | unavailable | error | not_applicable | not_run"
    },
    "exposure": {
      "<unit_id>": {
        "available": true,
        "status": "ok | timeout | unavailable | error | invalid_input | invalid_output",
        "error": null,
        "assessment": {
          "incident_id": "<sim_id>",
          "simulation_step": 1,
          "firefighter_id": "FF-01",
          "station_id": "STN-NORTH",
          "firefighter_row": 22,
          "firefighter_col": 20,
          "firefighter_cell_state": "UNBURNED | BURNING | BURNED",
          "in_active_fire": false,
          "in_burned_cell": false,
          "nearest_active_fire_distance_m": 806.226,
          "nearest_active_fire_cell": [29, 25],
          "predicted_threat_status": "AVAILABLE | EMPTY | MISSING",
          "intersects_predicted_threat": false,
          "wind_speed_mps": 9.5,
          "wind_direction_deg": 260.0,
          "wind_alignment": -0.4,
          "is_downwind_of_fire": false,
          "exposure_severity": "LOW | MODERATE | HIGH | CRITICAL",
          "heuristic_score": 0.05,
          "score_type": "HEURISTIC_RULE_BASED",
          "is_calibrated_probability": false,
          "reason_codes": ["..."],
          "recommended_precaution": "...",
          "assessment_completeness": "COMPLETE | PARTIAL",
          "missing_data": [],
          "limitations": ["..."]
        },
        "meta": { "model": "...", "device": "cpu", "processing_time_ms": 0.8 },
        "source": "http://localhost:8001/api/fire/exposure/assess",
        "fetched_at": "2026-12-21T00:00:00Z"
      }
    },
    "regional_impact": {
      "available": true,
      "status": "ok | timeout | unavailable | error | invalid_input | invalid_output",
      "error": null,
      "assessment": {
        "incident_id": "<sim_id>",
        "simulation_step": 1,
        "grid_burning_cells_count": 4,
        "grid_burned_cells_count": 0,
        "grid_affected_area_ha": 4.0,
        "predicted_threat_status": "AVAILABLE | EMPTY | MISSING",
        "predicted_threatened_cells_count": 6,
        "region_assessments": [
          {
            "region_id": "ZONE-C-VALLEY",
            "region_type": "RESIDENTIAL | ENVIRONMENTAL | INFRASTRUCTURE | OTHER",
            "total_cells": 575,
            "already_affected_cells_count": 4,
            "burning_cells_count": 4,
            "burned_cells_count": 0,
            "already_affected_area_ha": 4.0,
            "currently_threatened_cells_count": 6,
            "currently_threatened_area_ha": 6.0,
            "unclassified_cells_count": 0,
            "unthreatened_cells_count": 565,
            "exposure_classification": "NONE | THREATENED | PARTIALLY_AFFECTED | EXTENSIVELY_AFFECTED | INDETERMINATE",
            "asset_assessment_complete": false,
            "supporting_evidence": ["..."],
            "reason_codes": ["DEMO_ASSET_METADATA_UNVERIFIED"]
          }
        ],
        "assessment_completeness": "COMPLETE | INCOMPLETE",
        "missing_data": ["regional_asset_data", "verified_regional_asset_data"],
        "limitations": ["..."]
      },
      "meta": { "model": "...", "device": "cpu", "processing_time_ms": 1.1 },
      "source": "http://localhost:8001/api/fire/impact/assess",
      "fetched_at": "2026-12-21T00:00:00Z"
    }
  }
}
```

> **Note:** On `demo` zones, `asset_assessment_complete` is always `false` (strict V5 rule: `is_demo_metadata=true` never qualifies as verified real-world asset data).

---

## 4. Firefighters, Allocation & Stations

| Method | Path | Request Schema | Response Shape | Status Codes |
|---|---|---|---|---|
| `GET` | `/api/simulations/{simulation_id}/units` | — | `{ok, data: [{unit_id, callsign, station_id, row, col, status, capacity, remaining_resource, movement_range, cooldown_remaining, assignment, total_travel_distance, total_resource_consumed}], meta: {count}}` | `200`, `404` |
| `POST` | `/api/simulations/{simulation_id}/units` | `RegisterUnitRequest`: `unit_id` (req), `row` (`0–63`), `col` (`0–63`), `capacity` (`>0`), `movement_range` (`0–64`), `callsign?`, `station_id?`, `initial_resource?` (`>=0`) | `{ok, data: unit}` | `201`, `400`, `404`, `422` |
| `POST` | `/api/simulations/{simulation_id}/allocate` | `AllocateRequest`: `strategy="optimised"` (`"baseline"` \| `"optimised"`) | `{ok, data: allocation_plan}` | `200`, `404`, `422` |
| `GET` | `/api/simulations/{simulation_id}/stations` | — | `{ok, data: [{station_id, station_name, location: {row, col}, total_personnel, available_personnel, deployed_personnel, station_status, is_demo, created_at}], meta: {count}}` | `200`, `404` |
| `POST` | `/api/simulations/{simulation_id}/stations` | `RegisterStationRequest`: `station_id`, `station_name`, `row` (`0–63`), `col` (`0–63`), `total_personnel` (`>=0`), `available_personnel?`, `station_status="operational"` | `{ok, data: station}` | `201`, `400`, `404`, `422` |

---

## 5. Alerts & Approval-Based Multi-Station Dispatch

| Method | Path | Request Schema | Response Shape | Status Codes |
|---|---|---|---|---|
| `GET` | `/api/simulations/{simulation_id}/alerts?severity=` | Optional query `severity` (`CRITICAL\|HIGH\|MODERATE\|LOW`) | `{ok, data: [alert], meta: {count, thresholds}}` | `200`, `404` |
| `POST` | `/api/simulations/{simulation_id}/alerts/evaluate` | — | `{ok, data: {incident_id, active_burning_cells, evaluated_units, new_alerts, deduplicated_skipped, total_alerts, prediction_source, thresholds}}` | `200`, `404` |
| `POST` | `/api/simulations/{simulation_id}/alerts/{alert_id}/acknowledge` | `AcknowledgeAlertRequest`: `acknowledged_by="incident_commander"` | `{ok, data: alert}` | `200`, `404`, `422` |
| `GET` | `/api/simulations/{simulation_id}/dispatch` | — | `{ok, data: [dispatch_plan], meta: {count}}` | `200`, `404` |
| `POST` | `/api/simulations/{simulation_id}/dispatch` | `CreateDispatchRequest`: `incident_id`, `incident_row` (`0–63`), `incident_col` (`0–63`), `personnel_required` (`1–500`), `incident_severity="HIGH"`, `notes=""` | `{ok, data: dispatch_plan}` (`approval_status="pending_approval"`) | `201`, `400`, `404`, `422` |
| `POST` | `/api/simulations/{simulation_id}/dispatch/{dispatch_id}/approve` | `ApproveDispatchRequest`: `approved_by="authorized_operator"`, `decision="approve"` (`"approve"` \| `"reject"`) | `{ok, data: dispatch_plan}` | `200`, `400`, `404`, `422` |

---

## 6. Authoritative Backend Regional Impact, Recommendations & Evaluation

| Method | Path | Request Schema | Response Shape | Status Codes |
|---|---|---|---|---|
| `GET` | `/api/simulations/{simulation_id}/impact` | — | `{ok, data: BackendImpactAssessment}` (note: distinct from supplementary `ai_assessments.regional_impact`) | `200`, `404` |
| `POST` | `/api/simulations/{simulation_id}/impact/assess` | — | `{ok, data: BackendImpactAssessment}` | `200`, `404` |
| `GET` | `/api/simulations/{simulation_id}/recommendations` | — | `{ok, data: [{action_id, incident_id, region_id, priority, recommended_action, reason, supporting_evidence, expected_benefit, potential_consequence_if_delayed, authority_note, status, updated_by, created_at}], meta: {count}}` | `200`, `404` |
| `POST` | `/api/simulations/{simulation_id}/recommendations/{action_id}/status` | `UpdateRecommendationStatusRequest`: `status` (`proposed\|acknowledged\|escalated\|dismissed`), `updated_by="authorized_operator"` | `{ok, data: recommendation}` | `200`, `400`, `404`, `422` |
| `POST` | `/api/evaluations/run` | `RunEvaluationRequest`: `scenario_name`, `steps=24` (`1–144`), `seed=42`, `wind_speed=9.5`, `wind_direction_degrees=80.0`, `moisture_base=0.24`, `vegetation_base=0.78`, `ignitions?` | `{ok, data: {evaluation_id, baseline, optimised, comparison, methodology_note, ...}}` | `200`, `400`, `422` |
| `GET` | `/api/evaluations?limit=20` | Query `limit` (`1–100`) | `{ok, data: [evaluation], meta: {count}}` | `200`, `422` |

---

## 7. Known Integration Notes for Frontend

1. **AI `incident_id` difference:** Supplementary `ai_assessments` currently echo `simulation_id` (e.g. `"string"`), while backend alerts/impacts/recommendations use `"INC-{simulation_id}"` (e.g. `"INC-string"`).
2. **Demo asset verification:** Display `asset_assessment_complete: false` accurately as unverified/incomplete — never treat demo zones as verified demographics or infrastructure.
3. **Offline resilience:** UI must handle `ai_assessments.status.exposure` / `impact` values `unavailable`, `error`, `partial`, `not_applicable` without blocking simulation controls or showing AI failure as `LOW` risk.
4. **Prediction endpoint:** `/api/simulations/{id}/predictions` is provisional until the Mission 1 trained model and `/api/fire/predict` contract are finalized; `/grid` falls back to `prediction_source: "simulation_engine_estimate"`.
