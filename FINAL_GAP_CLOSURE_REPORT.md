# FIRELINE + THE BLACKOUT â€” Final Gap Closure Report

**Repository:** `E:\ooty-hacks-2026-regression`
**Branch:** `integration/fireline-blackout-adaption` @ `c9748d018be61d36e27da4e34f43107c9e7006f5`
**No commits, merges, pushes, or paid API calls performed.**

---

## 1. Improvements Implemented This Phase
1. **Complete `64Ã—64` (`4,096`-cell) BLACKOUT Probability Grids:**
   - Updated [blackout.py](file:///E:/ooty-hacks-2026-regression/backend/services/blackout.py) to expose `probability_grids` (`rows: 64, cols: 64, active_burning, cumulative_affected, newly_affected_30m, newly_affected_60m, uncertainty`) while preserving `top_cells[:12]` and all existing keys verbatim.
   - Added unit test `test_full_64x64_probability_grids_shape_bounds_distinct_and_leakage_free` in [test_blackout.py](file:///E:/ooty-hacks-2026-regression/backend/tests/test_blackout.py).
2. **Interactive 5-Layer `64Ã—64` Probability Canvas in BLACKOUT UI:**
   - Updated [BlackoutView.jsx](file:///E:/ooty-hacks-2026-regression/frontend/src/components/blackout/BlackoutView.jsx) with selectable layers (`30m New Spread`, `60m New Spread`, `Active Burning`, `Cumulative Affected`, `Uncertainty`) and click-to-inspect cell readout showing all 5 exact probabilities.
3. **Full-Grid Scientific Benchmark Scoring:**
   - Updated [run_scientific_benchmark.py](file:///E:/ooty-hacks-2026-regression/scripts/run_scientific_benchmark.py) to score all `4,096` cells (not truncated top-12) and assert zero future leakage across all 5 full grids.

## 2. Full-Grid BLACKOUT Benchmark Results (`SYNTHETIC_BENCHMARK_NOT_OFFICIAL`, `T=4`)
| Target | Brier Score | Log Loss | Precision | Recall | TP / FP / FN |
|---|---:|---:|---:|---:|---|
| Active Burning (`T=4`, `26` cells, thresh `0.5`) | **`0.001965`** | **`0.008360`** | **`0.9412`** | `0.6154` | `16 / 1 / 10` |
| `30-min` New Spread (`T+7`, `40` cells, thresh `0.25`) | `0.011487` | **`0.037186`** *(-62.6%)* | `0.3200` | **`1.0000`** *(40/40!)* | `40 / 85 / 0` |
| `60-min` New Spread (`T+10`, `104` cells, thresh `0.25`) | `0.031230` | **`0.198097`** *(-40.1%)* | `0.3662` | **`1.0000`** *(104/104!)* | `104 / 180 / 0` |

- **10-Seed Resource Optimisation:** **`9/10` wins (`90%`)**, mean burned area **`99.6 ha` â†’ `39.0 ha` (`-60.84%`)**, median **`113.0 ha` â†’ `17.5 ha`**.
- **Temporal Leakage Invariance:** **`PASS`** across all 5 full `64Ã—64` grids (`240` future packets blocked).

## 3. Automated Test & Build Results (All Exit `0`)
| Suite | Result |
|---|---|
| Backend pytest (`backend/tests/`) | **`117 passed, 63 subtests passed`** (`26.61s`) |
| AI-service fire pytest (Workspace B) | **`78 passed`** (`6.01s`) |
| Frontend Vitest (`npm.cmd test`) | **`20/20` files, `90/90` tests passed** (`16.09s`) |
| Production build (`npm.cmd run build`) | **Passed** (`754` modules, `921ms`) |
| ESLint (`npm.cmd run lint`) | **Passed** (`0` errors, `0` warnings) |
| `git diff --check` | **Passed** |

## 4. Remaining External Blockers
1. **Official `CAL01`, `BLIND01`, `BLIND02` datasets:** **`BLOCKED`** (`hits=0` locally; loader ready with SHA-256 & blind-label column guard).
2. **Authoritative GIS `crs` / `origin` metadata:** **`BLOCKED`** (`0` project GIS files across all 3 workspaces; live `/grid` returns `null`; schematic fallback preserved).
3. **Adaption AutoScientist:** Optional experiment not executed (held within `5.0`-credit cap). Historical Adaptive Data run is verified **`completed_cached`** (`500/500`, `2.66 MB`, SHA-256 `c54776fa4d070721c3ed6b2d04526a15233574fd207371e0bdf605f50e647fd4`).

## 5. Final Submission Readiness
**`READY WITH DOCUMENTED EXTERNAL BLOCKERS`** â€” all locally achievable engineering, scientific forecasting (`64Ã—64` full-grid probabilities), UI, offline, and testing gaps are closed and verified.
