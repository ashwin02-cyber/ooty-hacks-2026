# FIRELINE — Frontend API Integration Readiness

Status: **Snapshot V5 Approved for Backend Integration Preparation — Awaiting Verified Backend Contract**

This document defines the frontend API architecture, Snapshot V5 approval status, component-to-capability mapping, separate prediction workstream boundaries, and what is required from the backend lead (Ashwin) before live endpoint integration begins.

---

## 0. Snapshot V5 Approval & Workstream Separation

- **Snapshot V5 Approval Status:** Officially approved by the AI/ML lead for backend integration (`V3–V5` audit findings closed).
- **Approved Frontend Capabilities:**
  1. **Firefighter Exposure Assessments** (`SNAPSHOT_V5_EXPOSURE_CAPABILITY` in `src/api/dispatch.js`)
  2. **Regional Impact Assessments** (`SNAPSHOT_V5_IMPACT_CAPABILITY` in `src/api/impact.js`)
- **Integration Gate:** No UI components or service wrappers may call live assessment endpoints until the backend lead provides the verified FastAPI endpoint contract, request/response schemas, and integration test plan.
- **Separate Prediction Integration Workstream:**
  - Fire-spread prediction model integration is a **separate workstream** (`src/api/grid.js` `getSimulationPredictions`, `src/api/simulations.js`).
  - Approval of Snapshot V5 does **not** approve prediction model integration, does **not** alter simulation prediction behavior, and must **not** be bundled with exposure or impact endpoint wiring.

---

## 1. Current API Architecture

- **Transport Client**: [`frontend/src/api/client.js`](src/api/client.js)
  - `API_BASE_URL`: Configurable via `VITE_API_BASE_URL`, defaulting to `http://localhost:8000`.
  - `REQUEST_TIMEOUT_MS`: `10000` ms default timeout.
  - `apiClient`: Shared Axios instance with JSON headers and response interceptor error normalization.
  - `ApiError` & `normalizeApiError`: Normalizes HTTP errors (`404` -> `ENDPOINT_NOT_FOUND`, other HTTP -> `HTTP_ERROR`), timeouts (`TIMEOUT`), network failures (`NETWORK_ERROR`), and client errors (`CLIENT_ERROR`).
  - `safeApiRequest`: Non-throwing request wrapper returning `{ ok, data, error }`.
  - `checkBackendHealth`: Polls `GET /health` with `AbortSignal` support and validates `{ status: 'ok' }`.
- **Confirmed Endpoints (`CONFIRMED_ENDPOINTS`)**:
  - `GET /health` (actively called by `App.jsx`)
  - `GET /api/observations` (verified in `backend/main.py`, not yet wired to UI)
- **TypeScript Contract Declarations**: [`frontend/src/api/types/`](src/api/types/index.d.ts)
  - `common.d.ts`, `simulation.d.ts`, `dispatch.d.ts`, `impact.d.ts`, `index.d.ts`
  - All unconfirmed request/response payloads are typed as `unknown` (`UnconfirmedPayload`).

---

## 2. Existing Provisional Endpoints (NOT Called by UI)

All endpoints below are defined in `PROVISIONAL_ENDPOINTS` (`client.js`) and wrapped in domain service files, but **must not** be called from UI components until confirmed in FastAPI Swagger/OpenAPI:

| Domain | Service File | Provisional Endpoint |
|---|---|---|
| Simulation Lifecycle | `src/api/simulations.js` | `POST /api/simulations` |
| Simulation Lifecycle | `src/api/simulations.js` | `GET /api/simulations/{id}` |
| Simulation Lifecycle | `src/api/simulations.js` | `POST /api/simulations/{id}/start` |
| Simulation Lifecycle | `src/api/simulations.js` | `POST /api/simulations/{id}/pause` |
| Simulation Lifecycle | `src/api/simulations.js` | `POST /api/simulations/{id}/step` |
| Simulation Lifecycle | `src/api/simulations.js` | `POST /api/simulations/{id}/reset` |
| Grid & Predictions | `src/api/grid.js` | `GET /api/simulations/{id}/grid` |
| Grid & Predictions | `src/api/grid.js` | `GET /api/simulations/{id}/predictions` |
| Metrics | `src/api/metrics.js` | `GET /api/simulations/{id}/metrics` |
| Units | `src/api/units.js` | `GET /api/simulations/{id}/units` |
| Alerts & Dispatch | `src/api/dispatch.js` | `GET /api/simulations/{id}/alerts` |
| Alerts & Dispatch | `src/api/dispatch.js` | `POST /api/simulations/{id}/alerts/{alert_id}/acknowledge` |
| Alerts & Dispatch | `src/api/dispatch.js` | `GET /api/simulations/{id}/dispatch` |
| Alerts & Dispatch | `src/api/dispatch.js` | `POST /api/simulations/{id}/dispatch/{dispatch_id}/acknowledge` |
| Impact & Actions | `src/api/impact.js` | `GET /api/simulations/{id}/impact` |
| Impact & Actions | `src/api/impact.js` | `GET /api/simulations/{id}/recommendations` |
| Impact & Actions | `src/api/impact.js` | `POST /api/simulations/{id}/recommendations/{rec_id}/status` |

---

## 3. Confirmed Shared Facts

- **Grid dimensions**: `64 × 64` (`4,096` cells total).
- **Cell resolution**: `100m × 100m` (`1 hectare` per cell).
- **Simulation timestep**: `10 minutes` per step.
- **Actual fire states**: `unburned`, `burning`, `burned`, `non_fuel` (plus `uninitialized` before initialization).
- **Separation of concerns**:
  - Predicted spread is separate from actual fire state.
  - Containment is separate from actual fire state.
  - Actual verified regional impacts are separate from predicted future exposure.
- **JSON convention**: All backend JSON fields use `snake_case`.

---

## 4. Missing Backend Information & Required Request/Response Examples

Before live integration can start, the backend lead must provide confirmed FastAPI Swagger/OpenAPI schemas and actual JSON examples for:

1. **Simulation Lifecycle & Grid**:
   - Exact `POST /api/simulations` request body and created `simulation_id` response.
   - `GET /api/simulations/{id}/grid` response format (flat array vs. 2D matrix vs. sparse changed-cells delta, plus `crs` and `origin`).
   - `GET /api/simulations/{id}/predictions` format and how `prediction_step` maps to simulation timesteps.
2. **Firefighter Safety Alerts & Multi-Station Dispatch**:
   - Confirmed alert payload schema, `distance_to_fire_meters` availability/nullability, and `POST .../acknowledge` request/response.
   - Confirmed multi-station dispatch schema (`supporting_stations`, `personnel_requested`, `personnel_assigned`, `remaining_shortage`, `assignments`).
3. **Regional Impact & Action Recommendations**:
   - Confirmed regional geometry representation (grid bounds, cell list, or GeoJSON polygon) and exposure level enums.
   - Confirmed recommendation schema, explainability fields, and `POST .../status` allowed transitions.
4. **Error & Empty Payload Conventions**:
   - Confirmation of FastAPI HTTP status codes (`404`, `409`, `422`, `500`) and whether uncomputed metrics return `null`.

---

## 5. Snapshot V5 Component-to-Capability Mapping

### Capability 1: Firefighter Exposure Assessments (`DispatchAlertsView`)
*Important: Exposure assessments (heuristic/rule-based proximity, wind alignment, threat-zone intersection, and completeness) are **not** the same data structure as operational firefighter alerts (`alert_id`, `acknowledgement_status`).*

| Frontend Component / File | Role in Snapshot V5 Preparation | Data / Contract Boundary |
|---|---|---|
| `src/components/dispatch/DispatchAlertsView.jsx` | View container, map `safetyOverlays` coordination, `ProvenanceBanner` | Currently renders `DEMO_FIREFIGHTER_ALERTS`, `DEMO_DISPATCH_SUMMARY`, `DEMO_STATIONS`; prepared to host exposure assessment indicators separately from operational alerts once backend contract is confirmed. |
| `src/components/dispatch/AlertCentrePanel.jsx` | Operational alert list, severity filter, disabled demo `Acknowledge` | Expects alert records (`alert_id`, `alert_severity`, `distance_to_fire_meters`, `acknowledgement_status`). Do not overload with raw exposure-only payloads without a verified adapter. |
| `src/components/dispatch/MultiStationDispatchPanel.jsx` | Multi-station personnel requested/assigned/shortage & station ack table | Backend-owned dispatch orchestration; outside AI exposure assessment scope. |
| `src/components/dispatch/PersonnelAssignmentTable.jsx` | Tracked unit coordinates, status, remaining resource % | Backend-owned unit/personnel state; outside AI exposure assessment scope. |
| `src/api/dispatch.js` & `src/api/types/dispatch.d.ts` | Service boundary (`SNAPSHOT_V5_EXPOSURE_CAPABILITY`, `assessFirefighterExposure`) | Guarded with `CONTRACT_NOT_CONFIRMED`; `FirefighterExposureAssessmentRequest/Response` remain `unknown` until backend contract arrives. |

### Capability 2: Regional Impact Assessments (`ImpactRecommendationsView`)
*Important: Preserve the strict 3-way separation between **Actual affected exposure**, **Currently threatened exposure**, and **Predicted future exposure**, and never fabricate missing impact measurements or asset evidence.*

| Frontend Component / File | Role in Snapshot V5 Preparation | Data / Contract Boundary |
|---|---|---|
| `src/components/impact/ImpactRecommendationsView.jsx` | View container, map `impactOverlays` toggles (`Actual affected`, `Threatened`, `Predicted exposure`), `ProvenanceBanner` | Currently renders `DEMO_IMPACT_ASSESSMENT` and `DEMO_RECOMMENDATIONS` with explicit incomplete-assessment notice. |
| `src/components/impact/ImpactAssessmentPanel.jsx` | Renders `Actual affected regions`, `Currently threatened regions`, `Predicted future exposure`, and `incomplete_reasons` | Maps `null`/`undefined`/empty exposure fields to `Incomplete — unavailable` without fabricating values. |
| `src/components/impact/ActionRecommendationCentre.jsx` | Lists prioritized advisory recommendations (`DEMO_RECOMMENDATIONS`) | Operational recommendation records (demo-labelled); distinct from raw regional impact evidence. |
| `src/components/impact/ExplainableDecisionPanel.jsx` | Displays `reason`, `expected_benefit`, `potential_consequences`, `supporting_evidence`, `incomplete_assessment_notes` | Ready to surface verified assessment evidence and limitations without claiming calibrated probabilities. |
| `src/components/impact/RecommendationHistoryTable.jsx` | Filterable recommendation history (`pending`, `approved`, `executed`, `rejected`) | Backend-owned workflow status; remains demo-labelled until confirmed. |
| `src/api/impact.js` & `src/api/types/impact.d.ts` | Service boundary (`SNAPSHOT_V5_IMPACT_CAPABILITY`, `assessRegionalImpact`) | Guarded with `CONTRACT_NOT_CONFIRMED`; `RegionalImpactAssessmentRequest/Response` remain `unknown` until backend contract arrives. |

---

## 6. Frontend / Backend / AI Ownership Boundaries

```text
AI/ML Service  ──►  FastAPI Backend  ──►  React Frontend
```

- **AI/ML Service**: Fire-spread probabilities, exposure classification, environmental risk, regional impact indicators, recommendation support.
- **FastAPI Backend**: Simulation state machine, grid/unit/station state, alert orchestration, multi-station resource escalation, recommendation validation, dispatch/alert acknowledgement persistence.
- **React Frontend**: Geospatial visualization, layer toggles, alert/dispatch/impact/recommendation UI, loading/empty/error/offline states, strict provenance labelling (`DEMONSTRATION DATA` vs. `LIVE BACKEND`). Never calls AI/ML directly.

---

## 7. Contract Verification Checklist & Integration Test Preparation

### Contract Verification Checklist
- [ ] Backend FastAPI routes for Snapshot V5 exposure and impact endpoints verified in `/docs` (Swagger UI) with exact paths, HTTP methods, and status codes.
- [ ] Confirmed `snake_case` request/response JSON schemas and field-level nullability received from backend lead (Ashwin).
- [ ] `src/api/types/dispatch.d.ts` and `src/api/types/impact.d.ts` updated from `unknown` (`UnconfirmedPayload`) to verified schemas.
- [ ] Adapter/normalizer functions written to map confirmed backend responses into UI view models without mutating `demoDispatchData.js` or `demoImpactData.js`, and without conflating exposure assessments with operational alerts.
- [ ] `ProvenanceBanner` and header status switched to `LIVE BACKEND` only when live simulation data is actively fetched and confirmed.
- [ ] Guarded service boundaries (`assessFirefighterExposure`, `assessRegionalImpact`) wired only after contract verification; prediction model integration kept separate.

### Integration Test Preparation Requirements
- Mock confirmed FastAPI response envelopes (`200 OK`, `422 VALIDATION_ERROR`, `500`, timeout, network offline) in Vitest without hitting live servers.
- Verify explicit handling of `null` / missing fields (`distance_to_fire_meters: null`, missing `asset_data`, missing predicted spread) as `Incomplete — unavailable` / partial-assessment notices.
- Verify strict separation of `actual_affected_regions`, `threatened_regions`, and `predicted_exposure_regions` in UI rendering and map overlays.
- Verify `npm test`, `npm run build`, `npm run lint`, and `git diff --check` all pass before merging live integration.
