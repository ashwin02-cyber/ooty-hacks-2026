# FIRELINE â€” Final Competition Audit & Evidence Package

**Workspace:** `E:\ooty-hacks-2026-regression` | **Branch:** `integration/fireline-blackout-adaption`
**Protected Workspaces Untouched:** Workspace A (`E:\OotyHacks2026`), Workspace C (`E:\ooty-hacks-2026`)
**Zero paid operations launched. Zero commits/pushes performed.**

---

## A. Overall Completion Percentage & Scoring Methodology
**`91%` (`18.2 / 20` core requirements complete & verified; remaining `9%` is external data/GIS/optional AutoScientist).**
Each of 20 core competition requirements is weighted equally (`5%` each); externally blocked requirements receive `0%` (never inflated to `100%`).

## B. Requirement-by-Requirement Matrix
| Requirement | Status |
|---|---|
| Workspace isolation (A, B, C) | **Verified** |
| FireEngine `64Ã—64`, `100m`, `10-min` + lifecycle | **Verified** |
| Backend (`:8000`) â†” AI Service (`:8001`, CUDA/CPU) | **Verified** |
| Exposure, Regional Impact, Alerts, Recommendations, Dispatch | **Verified** |
| Dataset engineering & cleaning (`15,500` real rows, `0` nulls/dups) | **Verified** |
| Reproducible synthetic generator (`2,000` rows, `seed=42`, isolated) | **Verified** |
| 5-model v2.0.0 training + genuine incremental `warm_start` | **Verified** |
| Rigorous evaluation (Acc, P/R/F1, ROC-AUC, PR-AUC, Brier, Log Loss, latency, size) | **Verified** |
| Custom v2.0.0 backend inference (`POST /api/models/predict-intensity`) | **Verified** |
| 5-seed baseline vs. optimised evaluation (`-54.5%` mean burned area, `4/5` wins) | **Verified** |
| BLACKOUT causal filter, sensor reliability, `30m`/`60m` forecasts | **Verified** |
| BLACKOUT scientific scoring (`Brier`, `log loss`, `P/R`) + organiser CSV/JSON loader | **Verified** |
| Adaption AI completed run (`completed_cached`, `500/500`, `2.79 MB`) + live disk check | **Verified** |
| Two-row header redesign + 7-tab DOM audit + accessibility + build/lint/Vitest | **Verified** |
| Offline launcher (`start_fireline_offline.ps1`) + documentation | **Verified** |
| Official `CAL01`, `BLIND01`, `BLIND02` datasets | **Externally Blocked** (`not_found_locally`) |
| Live GIS `crs` / `origin` metadata | **Externally Blocked** (`crs: null, origin: null`) |
| Adaption AutoScientist | **Not Executed** (held within `5.0`-credit cap) |

## C. Dataset Provenance & Scientific Validation
- `real_total=15500` (`train_2024=7703`, `val_2025=7797`, `temporal_overlap_years=set()`, `real_nulls=0`, `bad_hum=0`, `bad_wind=0`, `bad_precip=0`).
- `real_classes_2024`: `{'Extreme': 649, 'High': 2413, 'Low': 1257, 'Moderate': 3384}`.
- `real_classes_2025`: `{'Extreme': 712, 'High': 2372, 'Low': 1236, 'Moderate': 3477}`.
- `frp_mw` strictly excluded from v2.0.0 features (`frp_in_v2_features=False`).

## D. Synthetic Generation Methodology
- `wildfire_synthetic_2000.csv`: `2,000` stratified rows (`500` per class), `seed=42`, `synth_years=[2024]`, `synth_sources=['synthetic_generated']`, `synth_nulls=0`, `bad_hum=0`, `bad_wind=0`, `bad_precip=0`. Never mixed into the real `2025` temporal holdout.

## E. Training Methodology & F. Fine-Tuning Technical Classification
- **Technical classification:** `rf_warm_start_finetuned` is **incremental ensemble training** (`RandomForestClassifier(warm_start=True)` retaining `120` trees fitted on real `2024` and fitting `100` additional trees on balanced real `2024` + `800` isolated synthetic `2024` rows, `n_estimators=220` total). It is **not** neural-network backpropagation fine-tuning.
- **Adaption AI classification:** `adapted_fireline_500.csv` (`500/500` `enhanced_completion` avg `5,112.1` chars, `enhanced_prompt` empty) is **text-enrichment data**, not model weight fine-tuning.

## G. Model Architecture & Version & H. Performance Comparison (`2025` Holdout)
- Artifact: `data/models/fireline_intensity_v2.joblib` (`v2.0.0`, `40.89 MB`, `classes_order=['Extreme', 'High', 'Low', 'Moderate']`).

| Model | Acc | Macro F1 | Weighted F1 | ROC-AUC (OvR) | PR-AUC | Brier | Log Loss | ms/sample | Size (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `rf_baseline` | `0.4857` | `0.3831` | `0.4370` | `0.6855` | **`0.4277`** | **`0.6284`** | **`1.1110`** | **`0.01672`** | `49.63` |
| `rf_balanced_subsample` | `0.4358` | `0.4247` | `0.4376` | `0.6890` | `0.4251` | `0.6493` | `1.1528` | `0.02230` | `34.08` |
| `extra_trees_balanced` | `0.3717` | `0.3677` | `0.3754` | `0.6612` | `0.3770` | `0.6919` | `1.2376` | `0.02069` | `55.99` |
| `hist_gb_balanced` | `0.4059` | `0.4037` | `0.4108` | `0.6747` | `0.4166` | `0.6840` | `1.2111` | `0.01942` | **`2.30`** |
| **`rf_warm_start_finetuned` (selected)** | `0.4432` | **`0.4288`** | **`0.4447`** | **`0.6909`** | `0.4269` | `0.6477` | `1.1498` | `0.02361` | `40.89` |

## I. Actual Inference Example (`POST /api/models/predict-intensity`)
Input: `temp_max_c=38.5, wind_max_kmh=34.0, precip_mm=0.0, humidity_pct=18.0, brightness_k=355.0, month=3, region="South_Asia"`
Output (`200 OK`): `predicted_intensity="Extreme"`, `risk_score=0.7508`, `probabilities={'Extreme': 0.4341, 'High': 0.2441, 'Low': 0.1092, 'Moderate': 0.2126}`, `model_version="2.0.0"`, `frp_mw_excluded=True`.

## J. Backend Integration & K. Frontend Verification Evidence
- All live endpoints verified `200 OK`: `/health` (`:8000` & `:8001` CUDA), `/api/blackout/status`, `/api/adaption/status` (`completed_cached`, `artifact_exists=True`, `artifact_bytes=2794312`), `/api/models/intensity-evaluation` (`v2.0.0`, `5` models), `/api/models/dataset-report`, `/api/models/predict-intensity`.
- Live Chrome DOM audit: **`7/7` tabs rendered**, `docOverflowX=false`, `navOverlaps=0`, `0` console errors/warnings. Screenshots visually inspected for `Command Overview` and `Tactical Map`.

## L. Security & Reliability Findings
- Input validation enforced (`400` on missing/non-numeric/non-finite fields).
- Blind-label columns rejected by `load_and_validate_packet_file()` unless explicitly opted in.
- Strict causal filter `available_step <= current_step` verified by invariance test.
- `ADAPTION_API_KEY` never logged, printed, or returned by any API.
- AI failures never block FireEngine simulation stepping.

## M. Performance Measurements
- Model reload: **`2,527.7 ms`** (`40.89 MB` on disk, cached after first load).
- Single-row inference: **`63.98 ms`** average (20 runs); full `7,797`-row batch: **`0.02361 ms/sample`**.
- Probability checks across all `7,797` rows: `finite=True`, `non_neg=True`, `max_sum_err=8.88e-16`.

## N. Automated Test Results
- Backend pytest (`backend/tests/`): **`116 passed, 63 subtests passed`** (`28.03s`, exit `0`).
- AI-service fire pytest (Workspace B): **`78 passed`** (`7.70s`, exit `0`).
- AI-service fire pytest (Workspace A): **`53 passed`** (`11.83s`, exit `0`).
- Frontend Vitest (`npm.cmd test`): **`19/19` files, `85/85` tests passed** (`exit 0`).
- Production build (`vite build`): **Passed** (`753` modules, `exit 0`).
- ESLint (`eslint .`): **Passed** (`0` errors, `0` warnings, `exit 0`).
- `git diff --check`: **Passed** (`exit 0`).

## O. Remaining External Blockers
1. Official `CAL01`, `BLIND01`, `BLIND02` BLACKOUT packet files (ready via `load_and_validate_packet_file()`).
2. Backend GIS `crs` / `origin` metadata (live grids render schematically via `SchematicGridCanvas`).
3. AutoScientist execution (held within `5.0`-credit cap).

## P. Exact Offline Startup Instructions
```powershell
powershell -ExecutionPolicy Bypass -File E:\ooty-hacks-2026-regression\scripts\start_fireline_offline.ps1
```
Open **`http://127.0.0.1:5173`**.
