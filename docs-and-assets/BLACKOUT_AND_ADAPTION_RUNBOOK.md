# FIRELINE + THE BLACKOUT + Adaption AI — Final Execution & Demo Runbook

## 1. Authoritative Workspace & Branch
- Workspace: `E:\ooty-hacks-2026-regression`
- Branch: `integration/fireline-blackout-adaption`
- Original redesign worktree (`E:\ooty-hacks-2026`, `redesign/forest-incident-operations-desk`) and AI-service clone (`E:\OotyHacks2026`, `feature/fireline-ai-service`) remain untouched.

## 2. One-Command Offline Startup
```powershell
powershell -ExecutionPolicy Bypass -File E:\ooty-hacks-2026-regression\scripts\start_fireline_offline.ps1
```
Services started locally:
- FastAPI Backend: `http://127.0.0.1:8000` (`/health`)
- AI/ML Service (CUDA enabled): `http://127.0.0.1:8001` (`/health`)
- React/Vite Dashboard: `http://127.0.0.1:5173`

## 3. THE BLACKOUT — Partial-Observability Pipeline
- Module: `backend/services/blackout.py`
- Endpoints: `GET /api/blackout/status`, `GET /api/blackout/demo?step=4`, `POST /api/blackout/reconstruct`
- Strict causal filter: `available_step <= current_step` (zero future-packet leakage).
- Rejects duplicates (`packet_id`), invalid coordinates (outside `0–63`), and implausible sensor readings (`temp < -30` or `> 1200 °C`, `humidity` outside `0–100%`, `confidence` outside `[0, 1]`).
- Tracks sensor health (`healthy` / `degraded` / `dropout`), computes confidence/recency-weighted hidden-state estimation (unknown cells never marked confirmed burning), distinct **30m (`+3 steps`)** and **60m (`+6 steps`)** noisy-OR spread forecasts, and uncertainty-aware containment recommendations.
- **Dataset status:** Organiser `CAL01`, `BLIND01`, `BLIND02` files are not present locally; `GET /api/blackout/demo` uses `SYNTHETIC_DEMO_BLACKOUT`. Submit real checkpoint packets via `POST /api/blackout/reconstruct` once supplied.

## 4. Adaption AI Integration (`adaption==0.21.0`)
- Verified uploaded dataset ID: **`8f63f42b-6daa-41aa-9251-dfddba72576d`** (`500` stratified rows, `instruction_dataset`, `0` blind labels).
- Zero-credit estimate verified: **`5.0` credits**, **`17.0` minutes**, `estimate_flag: true`, **`0` credits consumed so far**.
- Why `awaiting_input`: After `upload_file`, Adaption awaits `adapt()` / `run()` with `column_mapping` and `training_type`.
- **Hard-capped (`≤ 5.0` credits) runner:** Run in your terminal where `$env:ADAPTION_API_KEY` is set (never paste key in chat):
  ```powershell
  E:\OotyHacks2026\.venv\Scripts\python.exe E:\ooty-hacks-2026-regression\scripts\run_adaption_adaptive_data.py
  ```
  It re-verifies `estimate=True <= 5.0`, launches `adapt(estimate=False)`, polls `wait_for_completion()`, downloads `data\adaption_cache\adapted_fireline_500.csv`, and updates `data\adaption_cache\manifest.json`.
- **Offline fallback:** `GET /api/adaption/status` reads `data\adaption_cache\manifest.json` cleanly offline.
- **AutoScientist:** Inspected (`AutoscientistResource` exposes `create`, `list`, `list_models`, `recommend_hyperparams`, `wait_for_completion`, `download`); **not launched** to stay strictly within the authorised `5.0`-credit cap.

## 5. Wildfire Intensity ML Baseline (`wildfire_intensity_rf`)
- Script: `scripts/train_wildfire_intensity_model.py`
- Dataset: `wildfire_multi_region_dataset.csv` (`15,500` rows, `0` nulls, `0` duplicates; original CSV untouched).
- Engineered features: Tetens VPD proxy (`vpd_kpa`), `temp_humidity_ratio`, circular `month_sin`/`month_cos` (**`frp_mw` excluded to prevent target leakage**).
- Strict temporal holdout: Train **`2024` (`7,703` rows)** → Validate **`2025` (`7,797` rows)**.
- Verified metrics (`data/models/wildfire_intensity_eval.json`):
  - Accuracy: **`0.4848`**
  - Macro F1: **`0.3789`**
  - Weighted F1: **`0.4355`**
  - Per-class F1: Extreme `0.4778` (precision `0.7011`), High `0.3592`, Moderate `0.6090` (recall `0.7849`), Low `0.0695`.

## 6. Known Limitations
1. Organiser `CAL01`, `BLIND01`, `BLIND02` datasets are not present locally.
2. Live `ADAPTION_API_KEY` is not present inside Antigravity's shell; paid Adaptive Data run (`≤ 5.0` credits) awaits running `run_adaption_adaptive_data.py` in the user's authenticated terminal.
3. Live `/grid` returns `crs: null, origin: null`, so live maps render schematically until real GIS origin/CRS metadata is supplied.
4. `wildfire_intensity_rf` Low-class recall (`0.0396`) reflects class imbalance without FRP; tuning/resampling or AutoScientist can improve this once authorised.
