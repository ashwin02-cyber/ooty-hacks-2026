# FIRELINE — Frontend API Integration Readiness

Status: **Steps 1–5 Live Backend Integration Active (Predictions Workstream Remains Provisional)**

This document reflects the verified FastAPI backend contract (`backend/main.py`) currently wired into the React frontend (`src/api/`).

---

## 1. Current API Architecture

- **Transport Client**: [`frontend/src/api/client.js`](src/api/client.js)
  - `API_BASE_URL`: Configurable via `VITE_API_BASE_URL`, defaulting to `http://localhost:8000`.
  - `REQUEST_TIMEOUT_MS`: `10000` ms default timeout.
  - `apiClient`: Shared Axios instance with JSON headers and normalized `ApiError` responses.
  - `safeApiRequest`: Non-throwing `{ ok, data, error }` wrapper with `AbortSignal` support.
  - `checkBackendHealth`: Polls `GET /health` with `AbortSignal` support and validates `{ status: 'ok' }`.
- **Architecture invariant**: `AI/ML Service -> FastAPI Backend -> React Frontend`. The frontend never communicates directly with the AI service.

---

## 2. Confirmed Endpoints (`CONFIRMED_ENDPOINTS`)

All endpoints below are verified against `backend/main.py` and wired into `src/api/`:

| Domain | Service File | Endpoint |
|---|---|---|
| Health & Status | `src/api/client.js` | `GET /health`, `GET /api/system/status`, `GET /api/observations` |
| Simulation Lifecycle | `src/api/simulations.js` | `GET/POST /api/simulations`, `GET /api/simulations/{id}`, `POST /api/simulations/{id}/{start,pause,step,reset}` |
| Grid | `src/api/grid.js` | `GET /api/simulations/{id}/grid` |
| Metrics & Evaluations | `src/api/metrics.js` | `GET /api/simulations/{id}/metrics`, `POST /api/evaluations/run`, `GET /api/evaluations` |
| Units & Allocation | `src/api/units.js` | `GET /api/simulations/{id}/units`, `POST /api/simulations/{id}/allocate` |
| Alerts & Dispatch | `src/api/dispatch.js` | `GET /api/simulations/{id}/alerts`, `POST /api/simulations/{id}/alerts/evaluate`, `POST /api/simulations/{id}/alerts/{alert_id}/acknowledge`, `GET /api/simulations/{id}/stations`, `GET/POST /api/simulations/{id}/dispatch`, `POST /api/simulations/{id}/dispatch/{dispatch_id}/approve` |
| Regional Impact & Actions | `src/api/impact.js` | `GET /api/simulations/{id}/impact`, `POST /api/simulations/{id}/impact/assess`, `GET /api/simulations/{id}/recommendations`, `POST /api/simulations/{id}/recommendations/{action_id}/status` |

---

## 3. Provisional Endpoints (NOT Called by UI)

| Domain | Service File | Endpoint |
|---|---|---|
| Fire-spread predictions | `src/api/grid.js` | `GET /api/simulations/{id}/predictions` |

---

## 4. Confirmed Shared Data Contracts

- **Grid dimensions**: `64 × 64` (`4,096` cells total).
- **Cell resolution**: `100m × 100m` (`1 hectare` per cell).
- **Simulation timestep**: `10 minutes` per step.
- **Actual fire states**: `unburned`, `burning`, `burned`, `non_fuel`, `uninitialized`.
- **SQLite metrics history columns** (`GET /api/simulations/{id}/metrics` → `history[]`): `step`, `elapsed_minutes`, `total_burning_cells`, `total_burned_cells`, `total_burned_area_hectares`, `containment_time_minutes`, `resource_consumed`, `suppressed_cells`.
- **Area separation**: `total_burned_area_hectares` is burned-only; combined burned + active burning area is explicitly labelled when displayed.
- **Human-in-the-loop dispatch**: `POST /api/simulations/{id}/dispatch` creates `pending_approval` plans using explicit validated coordinates (`incident_row`, `incident_col` in `0..63`); operator commits or rejects via `POST /api/simulations/{id}/dispatch/{dispatch_id}/approve`.
- **Recommendation statuses**: `proposed`, `acknowledged`, `escalated`, `dismissed`.
- **Strict separation of live and demo data**: When live mode is active, static demo zones, units, weather, and map overlays are never presented as live backend state.
- **JSON convention**: All backend JSON fields use `snake_case`.
