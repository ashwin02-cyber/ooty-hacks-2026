
# FIRELINE — Backend API Contract

Version: 1.0
Status: Proposed and agreed for implementation

## 1. General conventions

- Backend: FastAPI
- JSON field naming: snake_case
- Grid dimensions: 64 × 64
- Total cells: 4096
- Cell resolution: 100m × 100m
- Simulation timestep: 10 minutes
- Backend is the single source of truth.

## 2. Simulation endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | /api/simulations | Create simulation |
| GET | /api/simulations/{id} | Get simulation status |
| POST | /api/simulations/{id}/start | Start simulation |
| POST | /api/simulations/{id}/pause | Pause simulation |
| POST | /api/simulations/{id}/step | Advance one timestep |
| POST | /api/simulations/{id}/reset | Reset simulation |

## 3. Grid endpoint

GET /api/simulations/{id}/grid

Returns the complete grid snapshot.

Each cell contains:

- row
- col
- fire_state
- predicted_spread_probability
- risk_level

Grid metadata:

- rows
- cols
- cell_size_meters
- crs
- origin

Geographic origin and CRS are pending confirmation from organiser datasets.

## 4. Grid update strategy

- Initial creation/reset: complete grid snapshot.
- Subsequent steps: changed cells and current simulation metadata.
- Each update includes current_step and elapsed_minutes.

## 5. Fire states

- uninitialized
- unburned
- burning
- burned
- non_fuel

Actual fire states must remain separate from AI predictions.

## 6. Prediction fields

- predicted_spread_probability
- risk_level
- prediction_step

Prediction values must come from the AI prediction pipeline.

## 7. Response-unit endpoint

GET /api/simulations/{id}/units

Unit fields:

- unit_id
- callsign
- row
- col
- status
- capacity
- remaining_resource
- assignment

## 8. Metrics endpoint

GET /api/simulations/{id}/metrics

Planned metrics:

- total_burning_cells
- total_burned_cells
- total_burned_area_hectares
- elapsed_minutes
- containment_time_minutes
- resource_consumed

Metrics not yet calculated must be returned as null or omitted, not fabricated.

## 9. AI service architecture

AI service → FastAPI backend → React frontend.

The frontend must not communicate directly with the AI service.

## 10. Geographic conventions

Proposed orientation:

- Row 0: northernmost row.
- Column 0: westernmost column.
- Rows increase southward.
- Columns increase eastward.

Actual CRS, grid origin and geographic bounds remain pending organiser dataset inspection.

Nilgiris demonstration coordinates must be labelled as demonstration geography.

## 11. Implementation status

Existing:
- GET /health
- GET /api/observations

Planned:
- All Fireline simulation, grid, metrics, prediction and unit endpoints.

No planned endpoint should be treated as implemented until verified through Swagger.
