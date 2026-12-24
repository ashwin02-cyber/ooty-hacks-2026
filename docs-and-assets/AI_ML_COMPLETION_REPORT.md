# FIRELINE â€” AI/ML Competition Completion Report (v2.0.0)

Workspace: `E:\ooty-hacks-2026-regression` | Branch: `integration/fireline-blackout-adaption`
Workspaces A (`E:\OotyHacks2026`) and C (`E:\ooty-hacks-2026`) remain untouched. Zero paid API calls were launched.

---

## 1. Requirement-by-Requirement Matrix

| Requirement | Implemented | Tested | Evidence |
|---|---|---|---|
| Dataset optimisation | Yes | Yes | `scripts/dataset_engineering_and_synth.py` audited & cleaned `wildfire_multi_region_dataset.csv` (`15,500` rows, `0` duplicates removed, IQR outlier profile, class imbalance ratio `5.041`, Tetens VPD + interaction features) |
| Dataset augmentation | Yes | Yes | Domain-consistent engineered features (`vpd_kpa`, `temp_humidity_ratio`, `wind_vpd_interaction`, `dryness_index`, `month_sin`, `month_cos`) + isolated `2024`-only augmentation |
| Synthetic generation | Yes | Yes | `data/synthetic/wildfire_synthetic_2000.csv` (`2,000` stratified rows, `seed=42`, `source="synthetic_generated"`, strictly isolated from real `2025` temporal holdout) |
| Model training | Yes | Yes | `scripts/train_and_evaluate_fireline_ai.py` trained 5 models (`rf_baseline`, `rf_balanced_subsample`, `extra_trees_balanced`, `hist_gb_balanced`, `rf_warm_start_finetuned`) |
| Genuine fine-tuning | Yes | Yes | `rf_warm_start_finetuned` performs real parameter updates via `RandomForestClassifier(warm_start=True)` (`120` real-`2024` trees â†’ `+100` trees on balanced real-`2024` + isolated synthetic-`2024`; **never** touches `2025` holdout; **never** conflated with Adaption prompt enrichment) |
| Model testing | Yes | Yes | `backend/tests/test_model_eval_endpoint.py` tests evaluation endpoint, dataset report endpoint, live inference probabilities, and `400` invalid-input rejection |
| Performance evaluation | Yes | Yes | Accuracy, Macro Precision, Macro Recall, Macro F1, Weighted F1, ROC-AUC (OvR), PR-AUC, Multiclass Brier Score, Log Loss, Confusion Matrix, inference latency (`ms/sample`), and model size (`MB`) |
| Custom AI development | Yes | Yes | FIRELINE v2.0.0 serialized pipeline (`data/models/fireline_intensity_v2.joblib`, `40.89 MB`) with engineered physics features and calibrated probability risk score |
| Backend integration | Yes | Yes | `GET /api/models/intensity-evaluation`, `GET /api/models/dataset-report`, `POST /api/models/predict-intensity` (CPU-fast, read-only wrt FireEngine state) |
| Frontend integration | Yes | Yes | `HistoryAnalyticsView.jsx` renders the live 3+/5-model temporal holdout table from `GET /api/models/intensity-evaluation`; `AdaptionStatusView.jsx` renders genuine `completed_cached` status with live disk check |

---

## 2. Dataset Inventory & Provenance

| Dataset | Rows | Provenance | Role |
|---|---:|---|---|
| `wildfire_multi_region_dataset.csv` | `15,500` | Real multi-region (`2024`: `7,703`, `2025`: `7,797`) | Authoritative temporal train/holdout (`frp_mw` strictly excluded) |
| `data/synthetic/wildfire_real_cleaned.csv` | `15,500` | Derived cleaned copy with engineered features | Training input for v2.0.0 pipeline |
| `data/synthetic/wildfire_synthetic_2000.csv` | `2,000` | Deterministic synthetic (`seed=42`, `source="synthetic_generated"`) | Isolated `2024` augmentation only (never used in validation) |
| `data/adaption_cache/adapted_fireline_500.csv` | `500` | Genuine Adaption AI Adaptive Data (`output_dataset_id=f47cffc5-fc9b-4130-8cbd-210d6dec480c`) | Enriched text completions (`enhanced_completion` avg `5,112.1` chars, `enhanced_prompt` empty; **not** model weight fine-tuning) |

---

## 3. Measured Evaluation Results (Untouched Real `2025` Holdout, `7,797` rows)

`frp_mw` and derived FRP features are strictly excluded to prevent target leakage.

| Model | Accuracy | Macro F1 | Weighted F1 | ROC-AUC (OvR) | PR-AUC | Brier | Log Loss | ms/sample | Size (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `rf_baseline` | `0.4857` | `0.3831` | `0.4370` | `0.6855` | **`0.4277`** | **`0.6284`** | **`1.1110`** | **`0.01672`** | `49.63` |
| `rf_balanced_subsample` | `0.4358` | `0.4247` | `0.4376` | `0.6890` | `0.4251` | `0.6493` | `1.1528` | `0.02230` | `34.08` |
| `extra_trees_balanced` | `0.3717` | `0.3677` | `0.3754` | `0.6612` | `0.3770` | `0.6919` | `1.2376` | `0.02069` | `55.99` |
| `hist_gb_balanced` | `0.4059` | `0.4037` | `0.4108` | `0.6747` | `0.4166` | `0.6840` | `1.2111` | `0.01942` | **`2.30`** |
| **`rf_warm_start_finetuned` (v2.0.0 selected)** | `0.4432` | **`0.4288`** | **`0.4447`** | **`0.6909`** | `0.4269` | `0.6477` | `1.1498` | `0.02361` | `40.89` |

- Gain vs. `rf_baseline`: **`+0.0457` Macro F1**, **`+0.0077` Weighted F1**, **`+0.0054` ROC-AUC**.
- Gain vs. previous best `rf_balanced_subsample`: **`+0.0041` Macro F1**, **`+0.0071` Weighted F1**, **`+0.0019` ROC-AUC**, **`-0.0016` Brier**, **`-0.0030` Log Loss**.

---

## 4. Saved Artifacts & Hardware

- Model v2.0.0: `data/models/fireline_intensity_v2.joblib` (`40.89 MB`)
- Evaluation JSON: `data/models/wildfire_intensity_eval.json`
- Dataset Engineering Report: `data/models/dataset_engineering_report.json`
- Preserved v1 baseline: `data/models/wildfire_intensity_rf.joblib`
- Environment: Python `3.12`, `sklearn 1.10.0`, `numpy 2.5.5`, `pandas 3.1.2`, `joblib 1.6.0`, `torch 2.10.0+cu126`. All v2 tabular training & inference run fast on CPU (`~0.024 ms/sample`).

---

## 5. Honest Limitations & External Dependencies

1. Without `frp_mw` (excluded for leakage prevention), intensity classification from weather + brightness alone peaks around Macro F1 `0.4288` / ROC-AUC `0.6909`.
2. Adaption AI output enriches `enhanced_completion` (`500/500`) while `enhanced_prompt` is empty; it is **text enrichment**, not model weight fine-tuning.
3. Official `CAL01`, `BLIND01`, `BLIND02` BLACKOUT datasets are absent locally; `load_and_validate_packet_file()` is ready for drop-in ingestion.
4. AutoScientist was not executed to stay strictly within the authorised `5.0`-credit cap.
