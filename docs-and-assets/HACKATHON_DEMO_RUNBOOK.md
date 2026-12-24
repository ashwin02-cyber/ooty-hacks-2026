# FIRELINE + THE BLACKOUT — Hackathon Demo Runbook

**Team HackHere | Ooty Hacks 2026 — The Summit Expedition**

## 1. Exact Startup Command
```powershell
powershell -ExecutionPolicy Bypass -File E:\ooty-hacks-2026-regression\scripts\start_fireline_offline.ps1
```
- Uses `E:\OotyHacks2026\.venv\Scripts\python.exe` (verified present).
- Checks listening ports `8000`, `8001`, and `5173` before spawning new windows (safe to re-run).
- Waits for health checks:
  - Backend: `http://127.0.0.1:8000/health` → `{"status":"ok","service":"backend"}`
  - AI/ML Service: `http://127.0.0.1:8001/health` → `{"status":"ok","service":"ai-service","device":"cuda"}` (CPU fallback if CUDA absent)
  - Dashboard: **`http://127.0.0.1:5173`**

## 2. Five-Act Demonstration Sequence (~7 minutes)
- **ACT 1 — The Problem (30s):** Wildfires spread rapidly under dynamic wind/slope/moisture while resources are limited and sensor networks can drop out.
- **ACT 2 — FIRELINE Core (2m):**
  1. Open **Command Overview** → point out clean two-row header, Mudumalai-Region demo map, `64×64` `100m` grid, `T+08 · Paused`, and explicit Demo/Live provenance.
  2. Click **Run / Step / Reset** to demonstrate deterministic `10-min` progression.
  3. Open **Tactical Map** → click a cell to inspect fire state, containment, terrain risk, and coordinates; explain why live backend `/grid` uses the honest `SchematicGridCanvas` when `crs: null, origin: null`.
  4. Open **Dispatch & Alerts** & **Impact & Actions** → show human-approved dispatch, firefighter exposure statuses, and regional impact honesty labels.
- **ACT 3 — THE BLACKOUT (2m):**
  1. Open **BLACKOUT** → show strict causal filter (`available_step <= current_step`), `future_packets_blocked`, duplicate/implausible rejection.
  2. Show sensor health (`dropout` / `degraded` / `healthy`), unknown cells never marked confirmed burning, and **distinct `30m` & `60m` forecasts**.
  3. Walk through uncertainty-aware containment recommendations. Clearly state `SYNTHETIC_DEMO_BLACKOUT` is used because official `CAL01`/`BLIND01`/`BLIND02` files are not present locally.
- **ACT 4 — Adaption AI (1m):**
  1. Open **Adaption AI** → point out the green primary banner: **`ADAPTIVE DATA — COMPLETED | REAL API EXECUTION VERIFIED | 500 / 500 ROWS PROCESSED | OFFLINE ARTIFACT AVAILABLE`**.
  2. Show Source ID (`8f63f42b-6daa-41aa-9251-dfddba72576d`), Output ID (`f47cffc5-fc9b-4130-8cbd-210d6dec480c`), Operation ID, and `adapted_fireline_500.csv · 2.66 MB` (`SHA-256: c54776fa4d070721c3ed6b2d04526a15233574fd207371e0bdf605f50e647fd4`).
  3. Show separate **Current API Connection (`DISCONNECTED`)** and **AutoScientist (`NOT EXECUTED`)** sections, and state clearly that Adaptive Data performed **text enrichment**, not model-weight fine-tuning.
- **ACT 5 — Results & ML Evidence (1.5m):**
  1. Open **History & Analytics** → show live **Baseline vs. Optimised** (`60.0 ha` vs `131.8 ha` mean across 5 seeds, `-54.5%`, `4/5` wins; `seed=42` outlier noted honestly).
  2. Show the **5-model v2.0.0 temporal holdout table** (`rf_warm_start_finetuned`, `Macro F1: 0.4288`, `ROC-AUC: 0.6909`, `frp_mw` excluded).
  3. Change weather inputs in **Scenario Risk Prediction** → click **Run Risk Prediction** (`POST /api/models/predict-intensity`) → show live probabilities, `1h/3h/6h` projected spread, and **Download CSV**.

## 3. Recovery & Offline Backup
- **No internet:** Core simulation, SQLite persistence, v2.0.0 CPU/CUDA inference, BLACKOUT reconstruction, and cached Adaption status all work offline without `ADAPTION_API_KEY`.
- **Backend restarted / port stuck:** Re-run `start_fireline_offline.ps1`; already-listening ports are skipped safely.
- **AI service offline:** Backend continues simulation stepping and reports unavailable AI assessments honestly rather than fabricating values.
