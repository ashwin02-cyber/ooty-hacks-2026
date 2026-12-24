# BLACKOUT Final Requirements Audit

**Repository:** `E:\ooty-hacks-2026-regression` | **Branch:** `integration/fireline-blackout-adaption` (`c9748d018be61d36e27da4e34f43107c9e7006f5`)

## 1. Requirement-by-Requirement Status
| Requirement | Implementation Location | Status |
|---|---|---|
| `64×64`, `100m`, `10-min` grid constraints | `backend/services/blackout.py` | **Implemented & Tested** |
| Strict causal filter (`available_step <= current_step`) | `filter_available_packets()` | **Implemented & Tested** |
| Event step vs available step separation | `SensorPacket` + `filter_available_packets()` | **Implemented & Tested** |
| Duplicate packet rejection (`packet_id`) | `filter_available_packets()` | **Implemented & Tested** |
| Invalid coordinate & implausible reading rejection | `is_valid_cell()`, `is_implausible_measurement()` | **Implemented & Tested** |
| Sensor reliability, conflict penalty & 4-step dropout | `_compute_sensor_health()` | **Implemented & Tested** |
| Confidence/recency-weighted hidden-state reconstruction | `reconstruct_blackout_state()` | **Implemented & Tested** |
| Unknown cells never marked confirmed burning | `reconstruct_blackout_state()` | **Implemented & Tested** |
| Zero future-leakage invariance | `test_zero_future_leakage_invariance` | **Implemented & Tested** |
| Distinct `30m` & `60m` noisy-OR forecasts | `reconstruct_blackout_state()` (`horizon_30m`, `horizon_60m`) | **Implemented & Tested** |
| Brier score, log loss, precision, recall helper | `score_blackout_predictions()` | **Implemented & Tested** |
| Organiser CSV/JSON loader + SHA-256 + blind-label guard | `load_and_validate_packet_file()` (`test_blackout_loader.py`) | **Implemented & Tested** |
| Uncertainty-aware containment recommendations | `_build_containment_recommendations()` | **Implemented & Tested** |
| Official `CAL01` development dataset | Not found locally (`hits=0`) | **Blocked by External Data** |
| Official `BLIND01` & `BLIND02` checkpoint datasets | Not found locally (`hits=0`) | **Blocked by External Data** |

## 2. Official Dataset Acquisition Checklist
Searched `E:\OotyHacks2026`, `E:\ooty-hacks-2026-regression`, `E:\ooty-hacks-2026`, `C:\Users\dharsithavetri\Downloads` — `0` matches found.
- Required format (`.csv` or `.json` with `packets` list): `packet_id`, `sensor_id`, `row`, `col`, `event_step`, `available_step`, `reported_state`, `confidence` (optional: `temperature_c`, `humidity_pct`).
- Once provided, ingest immediately via `load_and_validate_packet_file(path, dataset_label="CAL01"|"BLIND01"|"BLIND02")`.
- Currently operating strictly on clearly labelled `SYNTHETIC_DEMO_BLACKOUT`.
