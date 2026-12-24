# FIRELINE + THE BLACKOUT — Ooty Hacks 2026 (Team HackHere)

**FIRELINE** is an integrated wildfire intelligence, physics-based spread simulation, AI/ML risk assessment, and response coordination platform, paired with **THE BLACKOUT** bonus mission for resilient state reconstruction and forecasting under partial sensor observability.

---

## Architecture

```text
React 19 + Vite + Leaflet + Recharts (:5173)
                  │ HTTP (REST / JSON)
                  ▼
FastAPI Main Backend (:8000) + SQLite
  ├── Authoritative FireEngine (64×64 grid, 100 m cells, 10-min interval)
  ├── ResourceAllocator & Multi-Station Dispatch (human-approved)
  ├── THE BLACKOUT (causal filtering, sensor health, 64×64 5-layer probabilities, 30m/60m forecasts)
  ├── Adaption AI Offline Cache & Manifest Loader (data/adaption_cache/manifest.json)
  └── FIRELINE v2.0.0 Intensity Inference (POST /api/models/predict-intensity)
                  │ HTTP (optional, non-blocking)
                  ▼
Separate AI/ML Service (:8001, CUDA auto-detect + CPU fallback)
```

---

## Quick Offline Startup (Windows PowerShell)

```powershell
powershell -ExecutionPolicy Bypass -File E:\ooty-hacks-2026-regression\scripts\start_fireline_offline.ps1
```

Opens:
- **Frontend Dashboard:** `http://127.0.0.1:5173`
- **Main Backend API:** `http://127.0.0.1:8000` (`/health`, `/docs`)
- **AI/ML Service:** `http://127.0.0.1:8001` (`/health`)

---

## Key Capabilities & Verified Results

- **Primary Mission (FIRELINE):** Deterministic `64×64` Rothermel-inspired cellular automaton (`100 m` resolution, `10-min` step), firefighter exposure assessment, regional impact, alerts, human-approved multi-station dispatch, and **10-seed resource optimisation** (`9/10` wins, mean burned area reduced `99.6 ha → 39.0 ha`, `-60.84%`).
- **AI/ML v2.0.0 (`2024 → 2025` Strict Temporal Holdout, `frp_mw` Excluded):** `rf_warm_start_finetuned` (incremental ensemble training via `warm_start=True`, `220` trees) achieved **`Macro F1: 0.4288`**, **`Weighted F1: 0.4447`**, **`ROC-AUC: 0.6909`** on `7,797` untouched `2025` rows (`scripts/train_and_evaluate_fireline_ai.py`).
- **Bonus Mission (THE BLACKOUT):** Official `PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip` integrated (`CAL01`, `BLIND01`, `BLIND02`, 5 checkpoints each: `18, 30, 42, 54, 66`). Strict causal gate (`available_step <= current_step`), unit normalization (`pct`/`fraction`, `km/h`/`m/s`), sentinel rejection (`-999`, `wind_from_deg > 360`), `CAL01` monotonic `affected_now` F1 **`0.4190`** / `30m` Brier **`0.1591`** / `60m` Brier **`0.3971`**; `BLIND01` & `BLIND02` truth labels held out by organisers. Full `64×64` 5-layer UI canvas preserved.
- **Adaption AI (`adaption==0.21.0`):** Genuine Adaptive Data enrichment run verified **`completed_cached`** (`500/500` rows, `output_dataset_id: f47cffc5-fc9b-4130-8cbd-210d6dec480c`, `2.66 MB` CSV cached offline). Distinctly separates historical completion from current API connection (`ADAPTION_API_KEY`) and unexecuted `AutoScientist`.

---

## Testing

```powershell
# Backend & BLACKOUT tests
E:\OotyHacks2026\.venv\Scripts\python.exe -m pytest backend/tests/

# AI-service fire tests
E:\OotyHacks2026\.venv\Scripts\python.exe -m pytest tests/test_fire_simulation.py tests/test_fire_preprocessing.py tests/test_fire_exposure.py tests/test_fire_impact.py

# Frontend tests, lint & production build
Set-Location frontend
npm.cmd test
npm.cmd run lint
npm.cmd run build
```

Latest verified totals: **Backend `121 passed, 63 subtests`** | **AI-service `78 passed`** | **Frontend `20/20` files (`90/90` tests)** | **Build `754` modules** | **ESLint `0` errors/warnings**.

---

## Documentation & Runbooks

- [HACKATHON_DEMO_RUNBOOK.md](docs-and-assets/HACKATHON_DEMO_RUNBOOK.md) — 5-act demo script & offline recovery
- [TECHNICAL_PRESENTATION_GUIDE.md](docs-and-assets/TECHNICAL_PRESENTATION_GUIDE.md) — Architecture & scientific methodology
- [JUDGE_QA_PREPARATION.md](docs-and-assets/JUDGE_QA_PREPARATION.md) — 30 technical Q&A items
- [AI_ML_COMPLETION_REPORT.md](docs-and-assets/AI_ML_COMPLETION_REPORT.md) — Dataset engineering & 5-model v2.0.0 comparison
- [FINAL_SUBMISSION_CHECKLIST.md](FINAL_SUBMISSION_CHECKLIST.md) — Pre-submission audit checklist

---

## Known Limitations (Honest Scope)
1. Official `BLIND01` & `BLIND02` ground-truth labels are held out by the organisers (by design); probabilistic Brier/LogLoss/P/R/F1 are scored strictly on `CAL01` (`calibration_truth.csv`), while `BLIND01` & `BLIND02` output causal checkpoint reconstructions and containment recommendations.
2. Live backend `/grid` returns `crs: null, origin: null`, so live grids render via `SchematicGridCanvas` rather than fabricating geographic coordinates.
3. Optional Adaption AutoScientist was not executed to stay within the authorised `5.0`-credit cap.
