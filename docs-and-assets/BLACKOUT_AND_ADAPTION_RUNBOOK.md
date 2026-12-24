# FIRELINE + THE BLACKOUT + Adaption AI — Final Execution & Demo Runbook

## 1. Authoritative Workspaces & Branches
| Workspace | Path | Branch | Responsibility |
|---|---|---|---|
| **A — AI/ML Service** | `E:\OotyHacks2026` | `feature/fireline-ai-service` | Shared `.venv`, AI/ML models & CUDA-capable service |
| **B — Main Integration** | `E:\ooty-hacks-2026-regression` | `integration/fireline-blackout-adaption` | FastAPI backend (`:8000`), AI service (`:8001`), FireEngine, BLACKOUT, Adaption cache, React/Vite dashboard (`:5173`) |
| **C — Frontend Redesign** | `E:\ooty-hacks-2026` | `redesign/forest-incident-operations-desk` | Preserved Phase 1 redesign work (untouched) |

## 2. One-Command Offline Startup
```powershell
powershell -ExecutionPolicy Bypass -File E:\ooty-hacks-2026-regression\scripts\start_fireline_offline.ps1
```
The launcher checks whether ports `8000`, `8001`, and `5173` are already listening before starting new windows, uses `E:\OotyHacks2026\.venv\Scripts\python.exe`, and waits for `/health`:
- FastAPI Backend: `http://127.0.0.1:8000` (`/health`)
- AI/ML Service (auto-detects CUDA / CPU fallback): `http://127.0.0.1:8001` (`/health`)
- React/Vite Dashboard: `http://127.0.0.1:5173`

## 3. THE BLACKOUT — Partial-Observability Pipeline
- Module: `backend/services/blackout.py`
- Endpoints: `GET /api/blackout/status`, `GET /api/blackout/demo?step=4`, `POST /api/blackout/reconstruct`
- Strict causal filter: `available_step <= current_step` (zero future-packet leakage).
- Rejects duplicates (`packet_id`), invalid coordinates (outside `0–63`), and implausible sensor readings (`temp < -30` or `> 1200 °C`, `humidity` outside `0–100%`, `confidence` outside `[0, 1]`).
- Tracks sensor health (`healthy` / `degraded` / `dropout`), computes confidence/recency-weighted hidden-state estimation (unknown cells never marked confirmed burning), distinct **30m (`+3 steps`)** and **60m (`+6 steps`)** noisy-OR spread forecasts, and uncertainty-aware containment recommendations.
- **Dataset status:** Organiser `CAL01`, `BLIND01`, `BLIND02` files are not present locally; `GET /api/blackout/demo` uses `SYNTHETIC_DEMO_BLACKOUT`. Submit real checkpoint packets via `POST /api/blackout/reconstruct` once supplied.

## 4. Adaption AI Integration — COMPLETED (`adaption==0.21.0`)
- Status: **`completed_cached`** (no further paid calls needed — do not re-run `estimate=False`).
- Original dataset ID: **`8f63f42b-6daa-41aa-9251-dfddba72576d`** (`500` stratified rows, `instruction_dataset`, `0` blind labels).
- Output dataset ID: **`f47cffc5-fc9b-4130-8cbd-210d6dec480c`**
- Run ID: **`dataset-f47cffc5-fc9b-4130-8cbd-210d6dec480c-1798037685625`**
- Estimated credits: **`5.0`** (`multimodal_pricing_applied: false`, `idempotency_key` recorded).
- Column mapping used: `{"prompt": "prompt", "completion": "response"}` (exact `ColumnMapping` schema).
- Offline artifact: `data/adaption_cache/adapted_fireline_500.csv` (**`2,794,312` bytes**, **`500` rows**, `0` blind tokens).
  - Columns: `prompt, response, enhanced_prompt, enhanced_completion, confidence, fire_intensity, region`
  - Quality check: `prompt` (`0` empty, `0` duplicates, avg `258.6` chars), `response` (`0` empty, avg `169.9` chars), **`enhanced_completion`** (`0` empty, **`500/500` enriched**, avg **`5,112.1` chars**), `enhanced_prompt` (`500/500` empty — left blank by Adaption's instruction completion recipe).
  - Note: Adaptive Data enrichment is **not** model fine-tuning or deployment.
- **Offline fallback:** `GET /api/adaption/status` reads `data/adaption_cache/manifest.json` cleanly without internet or API key.
- **AutoScientist:** Not executed (kept within the authorised `5.0`-credit cap).

## 5. Wildfire Intensity ML Evaluation (3-Model Temporal Holdout)
- Script: `scripts/train_wildfire_intensity_model.py`
- Endpoint: `GET /api/models/intensity-evaluation` (read-only, displayed in **History & Analytics**)
- Dataset: `wildfire_multi_region_dataset.csv` (`15,500` rows, `0` nulls, `0` duplicates; original CSV untouched).
- Engineered features: Tetens VPD proxy (`vpd_kpa`), `temp_humidity_ratio`, circular `month_sin`/`month_cos` (**`frp_mw` excluded to prevent target leakage**).
- Strict temporal holdout: Train **`2024` (`7,703` rows)** → Validate **`2025` (`7,797` rows)**.

| Model | Accuracy | Macro F1 | Weighted F1 | Low F1 | Extreme F1 |
|---|---:|---:|---:|---:|---:|
| `rf_baseline` | `0.4848` | `0.3789` | `0.4355` | `0.0695` | `0.4778` |
| **`rf_balanced_subsample` (selected)** | `0.4336` | **`0.4250`** | **`0.4365`** | `0.3130` | **`0.4887`** |
| `extra_trees_balanced` | `0.3569` | `0.3522` | `0.3606` | `0.3399` | `0.3376` |

## 6. Known Limitations
1. Organiser `CAL01`, `BLIND01`, `BLIND02` datasets are not present locally; BLACKOUT uses `SYNTHETIC_DEMO_BLACKOUT`.
2. Live `/grid` returns `crs: null, origin: null`, so live maps render schematically via `SchematicGridCanvas` rather than fabricating Nilgiris coordinates.
3. In the exported Adaption CSV, `enhanced_completion` is enriched for all `500/500` rows while `enhanced_prompt` is empty (`500/500`).
4. `adaption==0.21.0` exposes no read-only account credit-balance endpoint. AutoScientist has not been executed.
5. Baseline vs. optimised evaluation (`EVAL-99EA69C4`) uses a heuristic allocator on synthetic terrain; results are reported strictly as measured (including where the heuristic underperforms baseline burned area).

## 7. Troubleshooting
- **Port already in use:** `start_fireline_offline.ps1` detects listening ports and skips duplicate launches safely.
- **No `ADAPTION_API_KEY` in shell:** Not required for demo — `GET /api/adaption/status` serves the verified `completed_cached` manifest offline.
- **AI service offline:** Backend continues simulation stepping safely and marks unavailable AI assessments honestly instead of fabricating values.
