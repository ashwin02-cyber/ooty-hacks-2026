# FIRELINE + THE BLACKOUT — Technical Presentation Guide

## 1. Architecture
```
React + Vite + Leaflet + Recharts (:5173)
              │ HTTP (REST / JSON)
              ▼
FastAPI Main Backend (:8000) + SQLite
  ├── Authoritative FireEngine (64×64, 100m, 10-min CA)
  ├── ResourceAllocator & Multi-Station Dispatch
  ├── BLACKOUT Causal Reconstruction & 30m/60m Forecasts
  ├── Adaption AI Offline Cache Loader (manifest.json)
  └── FIRELINE v2.0.0 Intensity Inference (lazy-loaded CPU)
              │ HTTP (optional, non-blocking)
              ▼
Separate AI/ML Service (:8001, CUDA auto-detect + CPU fallback)
```

## 2. Core Methodologies
- **FireEngine:** Double-buffered 8-connected (Moore) Rothermel-inspired cellular automaton incorporating fuel/vegetation density, moisture damping (`exp(-k_m * moisture)`), wind alignment (`cos(wind_dir, neighbor_dir)`), slope factor (`(elev_dst - elev_src) / horiz_dist_m`), and suppression effectiveness. Deterministic via random seed.
- **Dataset Engineering (`v2.0.0`):** Real `wildfire_multi_region_dataset.csv` (`15,500` rows, `0` nulls, `0` duplicates; `2024`: `7,703` train, `2025`: `7,797` untouched holdout; `frp_mw` strictly excluded to prevent target leakage) + engineered physics features (Tetens `vpd_kpa`, `temp_humidity_ratio`, `wind_vpd_interaction`, `dryness_index`, `month_sin`, `month_cos`) + isolated `2,000`-row synthetic dataset (`seed=42`, `year=2024`).
- **ML Model Selection (`2025` Holdout):** `rf_warm_start_finetuned` (incremental ensemble training via `RandomForestClassifier(warm_start=True)`: `120` real-`2024` trees + `100` balanced real/synth-`2024` trees, `n_estimators=220`) achieved **`Macro F1: 0.4288`**, **`Weighted F1: 0.4447`**, **`ROC-AUC: 0.6909`**, **`Brier: 0.6477`**, **`Log Loss: 1.1498`**.
- **BLACKOUT:** Strict causal gate (`available_step <= current_step`) separates event time from packet arrival time, rejects duplicate IDs / invalid coordinates / implausible measurements, degrades sensor reliability on conflicts & 4-step dropouts, never marks unknown cells confirmed burning, and propagates distinct noisy-OR `30m` (`+3 steps`) and `60m` (`+6 steps`) forecasts.
- **Resource Optimisation (5-Seed Benchmark):** Sequential priority-weighted allocator (`allocate_optimised`) reduced mean burned area from **`131.8 ha` → `60.0 ha` (`-54.5%`, `4/5` wins)** against baseline across seeds `42, 7, 13, 21, 99`. A proposed joint pair-matching variant degraded mean burned area to `167.6 ha` and was scientifically rejected.
- **Adaption AI:** Genuine Adaptive Data text-enrichment run completed (`500/500`, `2.66 MB` CSV, `enhanced_completion` avg `5,112.1` chars, `enhanced_prompt` empty). Clearly separated from model-weight fine-tuning and current API connection status.

## 3. Known Limitations
1. Official `CAL01`, `BLIND01`, `BLIND02` files are unavailable locally (`SYNTHETIC_DEMO_BLACKOUT` active; validated CSV/JSON loader ready).
2. Live backend `/grid` returns `crs: null, origin: null` (schematic rendering fallback used instead of fabricating GIS coordinates).
3. `frp_mw`-free intensity prediction peaks near `Macro F1: 0.4288` / `ROC-AUC: 0.6909`.
4. Adaption SDK `0.21.0` exposes no read-only account credit-balance endpoint; AutoScientist was not executed to stay within the `5.0`-credit cap.
