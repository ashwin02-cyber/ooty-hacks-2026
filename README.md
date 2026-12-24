# 🔥 FIRELINE + THE BLACKOUT
### AI-Powered Wildfire Intelligence, Prediction & Resilient Environmental Forecasting

**Ooty Hacks 2026 | Team HackHere**

FIRELINE is an integrated wildfire intelligence and response coordination platform combining physics-based fire spread simulation, machine learning-based risk assessment, environmental monitoring, and resource optimisation.

Paired with **THE BLACKOUT** bonus mission, the platform extends its capabilities to resilient environmental state reconstruction and forecasting under partial sensor observability.

Our goal is to transform environmental data into actionable intelligence that supports wildfire preparedness, situational awareness, and coordinated emergency response.

---

## 🚀 Project Overview

The platform consists of two integrated mission components:

| Component | Purpose |
|---|---|
| **FIRELINE** | Wildfire spread simulation, risk assessment, impact analysis, and response coordination |
| **THE BLACKOUT** | Sensor-aware state reconstruction, causal filtering, and short-term environmental forecasting |

The system combines deterministic simulation, machine learning, probabilistic forecasting, and human-approved response workflows through a unified web dashboard.

---

## 🏗️ System Architecture

```text
          React 19 + Vite
       Leaflet + Recharts
             (:5173)
                |
          HTTP REST / JSON
                |
                ▼
      FastAPI Main Backend
          + SQLite (:8000)
                |
     ┌──────────┼──────────────┐
     │          │              │
     ▼          ▼              ▼
 FireEngine  Resource       THE BLACKOUT
 64 × 64     Allocator      State Reconstruction
 Grid        Multi-Station  Sensor Health
             Dispatch       5-Layer Probabilities
                            30m / 60m Forecasts
     │          │              │
     ├──────────┼──────────────┤
     │                         │
     ▼                         ▼
 Adaption AI Cache       FIRELINE v2.0.0
 & Manifest Loader       Intensity Inference
                         POST /api/models/
                         predict-intensity
                |
                ▼
       Separate AI/ML Service
          (:8001)
       CUDA Auto-detection
        + CPU Fallback
```

### Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 19, Vite |
| Mapping | Leaflet |
| Data Visualisation | Recharts |
| Backend API | FastAPI, Python |
| Database | SQLite |
| Simulation | Deterministic cellular automaton |
| Machine Learning | Scikit-learn, Random Forest |
| AI/ML Service | Python, CUDA auto-detection, CPU fallback |
| Data Processing | Pandas, NumPy |
| Integration | REST API, JSON |
| Offline Support | Adaption AI cache and manifest loader |

---

# 🔥 PRIMARY MISSION — FIRELINE

FIRELINE provides an integrated environment for wildfire simulation, risk assessment, impact analysis, and response coordination.

### 1. Physics-Inspired Fire Spread Simulation

The authoritative FireEngine implements a deterministic, Rothermel-inspired cellular automaton.

**Simulation configuration:**

- Grid dimensions: `64 × 64` cells
- Spatial resolution: `100 metres per cell`
- Simulation interval: `10 minutes`
- Deterministic simulation behaviour
- Fire spread and regional impact assessment

### 2. AI/ML-Based Wildfire Intensity Assessment

FIRELINE v2.0.0 introduces a machine learning inference pipeline for wildfire intensity prediction.

**Model:** `rf_warm_start_finetuned`

**Training and evaluation methodology:**

- Strict temporal holdout: 2024 training period → 2025 evaluation period
- Evaluation dataset: 7,797 untouched 2025 rows
- `frp_mw` excluded from the feature set
- Incremental ensemble training using `warm_start=True`
- Random Forest with 220 trees

**Verified evaluation metrics:**

| Metric | Result |
|---|---:|
| Macro F1 | **0.4288** |
| Weighted F1 | **0.4447** |
| ROC-AUC | **0.6909** |

Evaluation script:

`scripts/train_and_evaluate_fireline_ai.py`

### 3. Firefighter Exposure & Regional Impact

FIRELINE includes capabilities for:

- Firefighter exposure assessment
- Regional impact analysis
- Wildfire alerts
- Fire spread monitoring
- Response situation awareness

### 4. Resource Allocation & Multi-Station Dispatch

The ResourceAllocator supports coordinated resource allocation across multiple response stations.

Dispatch decisions remain **human-approved**, maintaining human oversight over operational response.

**10-seed resource optimisation results:**

| Measurement | Result |
|---|---:|
| Optimisation wins | 9 out of 10 |
| Mean burned area before optimisation | 99.6 ha |
| Mean burned area after optimisation | 39.0 ha |
| Reduction in mean burned area | **60.84%** |

These results demonstrate the effectiveness of the tested resource optimisation strategy under the evaluated simulation scenarios.

---

# 🌑 BONUS MISSION — THE BLACKOUT

THE BLACKOUT addresses the challenge of reconstructing environmental conditions and forecasting fire-related state when sensor observations are incomplete, delayed, or partially unavailable.

### 1. Official Dataset Integration

The platform integrates the official:

`PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip`

Integrated scenarios:

- `CAL01`
- `BLIND01`
- `BLIND02`

Each scenario contains five checkpoints:

`18, 30, 42, 54, 66`

### 2. Causal Filtering

The system enforces a strict causal availability rule:

```python
available_step <= current_step
```

This prevents information from future simulation steps from being used during current-state reconstruction.

### 3. Sensor Data Validation

The processing pipeline includes:

- Unit normalisation between `pct` and `fraction`
- Wind-speed conversion between `km/h` and `m/s`
- Sentinel-value rejection, including `-999`
- Invalid wind-direction rejection when `wind_from_deg > 360`
- Sensor health and observation availability handling

### 4. Probabilistic State Reconstruction

THE BLACKOUT maintains a complete `64 × 64` five-layer probability representation.

It supports:

- Environmental state reconstruction
- Sensor-aware probability estimation
- Causal checkpoint processing
- 30-minute forecasting
- 60-minute forecasting
- Containment recommendations

### 5. Calibration Results

The following metrics were evaluated on the `CAL01` calibration scenario:

| Metric | Result |
|---|---:|
| Monotonic affected-now F1 | **0.4190** |
| 30-minute Brier Score | **0.1591** |
| 60-minute Brier Score | **0.3971** |

**Blind scenario evaluation:** The `BLIND01` and `BLIND02` ground-truth labels are held out by the organisers. The system produces causal checkpoint reconstructions and containment recommendations without accessing those hidden labels.

---

# 🧠 ADAPTION AI — OFFLINE DATA ENRICHMENT

FIRELINE integrates Adaption AI (`adaption==0.21.0`) to support adaptive data enrichment and offline dataset availability.

### Verified enrichment run

| Property | Result |
|---|---|
| Execution status | `completed_cached` |
| Rows processed | 500 / 500 |
| Cached output size | 2.66 MB |
| Offline manifest | `data/adaption_cache/manifest.json` |
| Output dataset ID | `f47cffc5-fc9b-4130-8cbd-210d6dec480c` |

The platform distinguishes between a previously completed and cached enrichment run and a current API connection requiring `ADAPTION_API_KEY`.

The optional AutoScientist workflow was not executed.

---

# 🖥️ Running FIRELINE Offline

### Prerequisites

- Windows
- Python environment with project dependencies installed
- Node.js and npm
- Project files and required local data/model artefacts

### Start the platform

Open PowerShell and execute:

```powershell
powershell -ExecutionPolicy Bypass -File E:\ooty-hacks-2026-regression\scripts\start_fireline_offline.ps1
```

### Available services

| Service | URL |
|---|---|
| Frontend Dashboard | http://127.0.0.1:5173 |
| Main Backend API | http://127.0.0.1:8000 |
| Backend Health | http://127.0.0.1:8000/health |
| API Documentation | http://127.0.0.1:8000/docs |
| AI/ML Service | http://127.0.0.1:8001 |
| AI/ML Health | http://127.0.0.1:8001/health |

---

# 🧪 Testing & Verification

The project includes backend, AI-service, and frontend testing.

### Backend and BLACKOUT tests

```powershell
E:\OotyHacks2026\.venv\Scripts\python.exe -m pytest backend/tests/
```

### AI-service fire simulation tests

```powershell
E:\OotyHacks2026\.venv\Scripts\python.exe -m pytest tests/test_fire_simulation.py tests/test_fire_preprocessing.py tests/test_fire_exposure.py tests/test_fire_impact.py
```

### Frontend tests

```powershell
Set-Location frontend
npm.cmd test
```

### Frontend lint

```powershell
npm.cmd run lint
```

### Production build

```powershell
npm.cmd run build
```

### Latest reported verification results

| Test Area | Result |
|---|---:|
| Backend | 121 passed |
| Backend subtests | 63 |
| AI-service | 78 passed |
| Frontend test files | 20 / 20 |
| Frontend tests | 90 / 90 |
| Production build | 754 modules |
| ESLint | 0 errors / warnings |

---

# ⚠️ Known Limitations & Honest Scope

1. **Blind evaluation:** Official `BLIND01` and `BLIND02` ground-truth labels are held out by the organisers. Probabilistic evaluation metrics are therefore calculated on `CAL01` using `calibration_truth.csv`.

2. **Geographic coordinates:** The live backend `/grid` endpoint currently returns `crs: null` and `origin: null`. The frontend therefore uses `SchematicGridCanvas` instead of fabricating geographic coordinates.

3. **Adaption AutoScientist:** The optional AutoScientist workflow was not executed to remain within the authorised 5.0-credit cap.

---

# 📚 Documentation & Technical Resources

Detailed project documentation and demonstration resources:

| Document | Description |
|---|---|
| [Hackathon Demo Runbook](docs-and-assets/HACKATHON_DEMO_RUNBOOK.md) | Five-act demonstration script and offline recovery |
| [Technical Presentation Guide](docs-and-assets/TECHNICAL_PRESENTATION_GUIDE.md) | Architecture and scientific methodology |
| [Judge Q&A Preparation](docs-and-assets/JUDGE_QA_PREPARATION.md) | 30 technical questions and answers |
| [AI/ML Completion Report](docs-and-assets/AI_ML_COMPLETION_REPORT.md) | Dataset engineering and five-model v2.0.0 comparison |
| [Final Submission Checklist](FINAL_SUBMISSION_CHECKLIST.md) | Pre-submission audit checklist |

---

# 🎯 Project Objective

FIRELINE + THE BLACKOUT demonstrates how physics-inspired simulation, machine learning, causal data processing, probabilistic forecasting, and coordinated resource allocation can be integrated into a unified wildfire intelligence platform.

By combining deterministic fire modelling with AI-assisted assessment and resilient state reconstruction, the project aims to support better environmental situational awareness and more informed disaster-response decisions.

**Built with purpose by Team HackHere — Ooty Hacks 2026.**

---

*FIRELINE + THE BLACKOUT | AI • Environmental Intelligence • Wildfire Resilience*
