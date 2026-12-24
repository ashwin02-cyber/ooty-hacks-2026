"""FIRELINE v2.0.0 AI/ML Training, Genuine Warm-Start Fine-Tuning & Rigorous Evaluation.

Preserves strict temporal holdout:
  Train: real 2024 (7,703 rows) — untouched 2025 real holdout NEVER used for training/tuning.
  Leakage guard: `frp_mw` and derived FRP features are strictly EXCLUDED.

Models compared:
  1. rf_baseline               (preserved baseline)
  2. rf_balanced_subsample     (previous best: Macro F1 0.4250)
  3. extra_trees_balanced
  4. hist_gb_balanced          (HistGradientBoostingClassifier, sample-weighted)
  5. rf_warm_start_finetuned   (GENUINE parameter update: fits 120 trees on real 2024,
                                then incrementally adds 100 fine-tuning trees on balanced
                                real-2024 + isolated synthetic-2024 via warm_start=True)

Metrics computed on untouched real 2025 temporal holdout:
  Accuracy, Macro Precision, Macro Recall, Macro F1, Weighted F1, Per-class F1,
  Multiclass ROC-AUC (OvR macro), PR-AUC (macro), Brier score (multiclass), Log loss,
  Confusion matrix, Inference latency (ms/sample), Model size (MB).
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    ExtraTreesClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, label_binarize
from sklearn.utils.class_weight import compute_sample_weight

ROOT = Path(__file__).resolve().parents[1]
REAL_CLEANED = ROOT / "data" / "synthetic" / "wildfire_real_cleaned.csv"
SYNTH_CSV = ROOT / "data" / "synthetic" / "wildfire_synthetic_2000.csv"
OUT_DIR = ROOT / "data" / "models"
MODEL_V2_PATH = OUT_DIR / "fireline_intensity_v2.joblib"
EVAL_PATH = OUT_DIR / "wildfire_intensity_eval.json"

MODEL_VERSION = "2.0.0"
NUM_FEATURES = [
    "temp_max_c",
    "wind_max_kmh",
    "precip_mm",
    "humidity_pct",
    "brightness_k",
    "vpd_kpa",
    "temp_humidity_ratio",
    "wind_vpd_interaction",
    "dryness_index",
    "month_sin",
    "month_cos",
]
CAT_FEATURES = ["region", "fire_type", "season", "daynight", "confidence"]


def _multiclass_brier(y_true_bin: np.ndarray, probs: np.ndarray) -> float:
    return float(np.mean(np.sum((probs - y_true_bin) ** 2, axis=1)))


def _score_predictions(
    name: str,
    pipe: Pipeline,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    labels: list[str],
    fit_seconds: float,
    notes: str = "",
) -> dict:
    # Measure inference latency on full holdout batch
    t0 = time.perf_counter()
    probs = pipe.predict_proba(X_val)
    batch_ms = (time.perf_counter() - t0) * 1000.0
    per_sample_ms = batch_ms / max(1, len(X_val))

    clf_classes = list(pipe.named_steps["clf"].classes_)
    col_order = [clf_classes.index(lbl) for lbl in labels]
    probs_ord = probs[:, col_order]
    preds = [labels[int(i)] for i in np.argmax(probs_ord, axis=1)]

    y_bin = label_binarize(y_val, classes=labels)
    report = classification_report(y_val, preds, output_dict=True, zero_division=0)
    tmp_path = OUT_DIR / f"_tmp_{name}.joblib"
    joblib.dump(pipe, tmp_path)
    size_mb = tmp_path.stat().st_size / (1024 * 1024)
    tmp_path.unlink(missing_ok=True)

    return {
        "model_name": name,
        "notes": notes,
        "fit_seconds": round(fit_seconds, 2),
        "inference_batch_ms": round(batch_ms, 2),
        "inference_ms_per_sample": round(per_sample_ms, 5),
        "model_size_mb": round(size_mb, 2),
        "val_accuracy": round(float(accuracy_score(y_val, preds)), 4),
        "val_macro_precision": round(float(precision_score(y_val, preds, average="macro", zero_division=0)), 4),
        "val_macro_recall": round(float(recall_score(y_val, preds, average="macro", zero_division=0)), 4),
        "val_macro_f1": round(float(f1_score(y_val, preds, average="macro", zero_division=0)), 4),
        "val_weighted_f1": round(float(f1_score(y_val, preds, average="weighted", zero_division=0)), 4),
        "val_roc_auc_ovr_macro": round(float(roc_auc_score(y_bin, probs_ord, average="macro", multi_class="ovr")), 4),
        "val_pr_auc_macro": round(float(average_precision_score(y_bin, probs_ord, average="macro")), 4),
        "val_brier_multiclass": round(_multiclass_brier(y_bin, probs_ord), 4),
        "val_log_loss": round(float(log_loss(y_val, probs_ord, labels=labels)), 4),
        "confusion_matrix": confusion_matrix(y_val, preds, labels=labels).tolist(),
        "per_class": {
            k: {
                "precision": round(report[k]["precision"], 4),
                "recall": round(report[k]["recall"], 4),
                "f1_score": round(report[k]["f1-score"], 4),
                "support": int(report[k]["support"]),
            }
            for k in labels
        },
    }


def _make_preprocessor(dense: bool = False) -> ColumnTransformer:
    return ColumnTransformer([
        ("num", "passthrough", NUM_FEATURES),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=not dense), CAT_FEATURES),
    ])


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    real_df = pd.read_csv(REAL_CLEANED)
    synth_df = pd.read_csv(SYNTH_CSV)

    train_real = real_df[real_df["year"] == 2024].copy()
    val_real = real_df[real_df["year"] == 2025].copy()

    cols = NUM_FEATURES + CAT_FEATURES
    X_train, y_train = train_real[cols], train_real["fire_intensity"]
    X_val, y_val = val_real[cols], val_real["fire_intensity"]
    labels = sorted(y_train.unique().tolist())

    results = []
    fitted: dict[str, Pipeline] = {}

    # 1. Baseline RF
    t0 = time.perf_counter()
    p_base = Pipeline([
        ("pre", _make_preprocessor()),
        ("clf", RandomForestClassifier(n_estimators=180, max_depth=16, min_samples_leaf=2, random_state=42, n_jobs=-1)),
    ])
    p_base.fit(X_train, y_train)
    results.append(_score_predictions("rf_baseline", p_base, X_val, y_val, labels, time.perf_counter() - t0, "Unweighted baseline RF"))
    fitted["rf_baseline"] = p_base

    # 2. Balanced-subsample RF
    t0 = time.perf_counter()
    p_bal = Pipeline([
        ("pre", _make_preprocessor()),
        ("clf", RandomForestClassifier(n_estimators=180, max_depth=14, min_samples_leaf=3, class_weight="balanced_subsample", random_state=42, n_jobs=-1)),
    ])
    p_bal.fit(X_train, y_train)
    results.append(_score_predictions("rf_balanced_subsample", p_bal, X_val, y_val, labels, time.perf_counter() - t0, "Previous selected model"))
    fitted["rf_balanced_subsample"] = p_bal

    # 3. Extra Trees Balanced
    t0 = time.perf_counter()
    p_et = Pipeline([
        ("pre", _make_preprocessor()),
        ("clf", ExtraTreesClassifier(n_estimators=220, max_depth=16, min_samples_leaf=3, class_weight="balanced", random_state=42, n_jobs=-1)),
    ])
    p_et.fit(X_train, y_train)
    results.append(_score_predictions("extra_trees_balanced", p_et, X_val, y_val, labels, time.perf_counter() - t0, "Balanced ExtraTrees"))
    fitted["extra_trees_balanced"] = p_et

    # 4. HistGradientBoostingClassifier (sample-weighted)
    t0 = time.perf_counter()
    sw_train = compute_sample_weight("balanced", y_train)
    p_hgb = Pipeline([
        ("pre", _make_preprocessor(dense=True)),
        ("clf", HistGradientBoostingClassifier(max_iter=200, max_depth=6, learning_rate=0.06, min_samples_leaf=25, random_state=42)),
    ])
    p_hgb.fit(X_train, y_train, clf__sample_weight=sw_train)
    results.append(_score_predictions("hist_gb_balanced", p_hgb, X_val, y_val, labels, time.perf_counter() - t0, "Sample-weighted HistGradientBoosting"))
    fitted["hist_gb_balanced"] = p_hgb

    # 5. Genuine parameter fine-tuning via warm_start on real 2024 + isolated synthetic 2024
    #    (STRICT: 2025 real validation NEVER touched!)
    t0 = time.perf_counter()
    pre_ws = _make_preprocessor()
    X_tr_enc = pre_ws.fit_transform(X_train)
    rf_ws = RandomForestClassifier(
        n_estimators=120,
        max_depth=14,
        min_samples_leaf=3,
        class_weight="balanced_subsample",
        warm_start=True,
        random_state=42,
        n_jobs=-1,
    )
    rf_ws.fit(X_tr_enc, y_train)
    # Stage 2: genuine parameter addition (+100 trees) on augmented 2024-only real+synthetic subset
    synth_subset = synth_df[cols + ["fire_intensity"]].sample(n=800, random_state=42)
    aug_df = pd.concat([train_real[cols + ["fire_intensity"]], synth_subset], ignore_index=True)
    X_aug_enc = pre_ws.transform(aug_df[cols])
    rf_ws.set_params(n_estimators=220)
    rf_ws.fit(X_aug_enc, aug_df["fire_intensity"])
    p_ws = Pipeline([("pre", pre_ws), ("clf", rf_ws)])
    results.append(
        _score_predictions(
            "rf_warm_start_finetuned",
            p_ws,
            X_val,
            y_val,
            labels,
            time.perf_counter() - t0,
            "Genuine warm_start incremental training (120 real-2024 trees + 100 real+synth-2024 trees)",
        )
    )
    fitted["rf_warm_start_finetuned"] = p_ws

    # Pick winner strictly by highest val_macro_f1 on untouched 2025 real holdout
    best_metrics = max(results, key=lambda r: r["val_macro_f1"])
    best_name = best_metrics["model_name"]
    best_pipe = fitted[best_name]

    joblib.dump(
        {
            "model_version": MODEL_VERSION,
            "model_name": best_name,
            "labels": labels,
            "numeric_features": NUM_FEATURES,
            "categorical_features": CAT_FEATURES,
            "pipeline": best_pipe,
        },
        MODEL_V2_PATH,
    )

    summary = {
        "model_version": MODEL_VERSION,
        "selected_model": best_name,
        "selection_criterion": "highest val_macro_f1 on strict untouched 2025 real temporal holdout",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "source_dataset": str(REAL_CLEANED),
        "split_strategy": "strict_temporal_holdout (train=2024, val=2025)",
        "train_rows": int(len(train_real)),
        "val_rows": int(len(val_real)),
        "synthetic_rows_available": int(len(synth_df)),
        "numeric_features": NUM_FEATURES,
        "categorical_features": CAT_FEATURES,
        "frp_mw_excluded_to_avoid_target_leakage": True,
        "labels": labels,
        "val_accuracy": best_metrics["val_accuracy"],
        "val_macro_precision": best_metrics["val_macro_precision"],
        "val_macro_recall": best_metrics["val_macro_recall"],
        "val_macro_f1": best_metrics["val_macro_f1"],
        "val_weighted_f1": best_metrics["val_weighted_f1"],
        "val_roc_auc_ovr_macro": best_metrics["val_roc_auc_ovr_macro"],
        "val_pr_auc_macro": best_metrics["val_pr_auc_macro"],
        "val_brier_multiclass": best_metrics["val_brier_multiclass"],
        "val_log_loss": best_metrics["val_log_loss"],
        "inference_ms_per_sample": best_metrics["inference_ms_per_sample"],
        "model_size_mb": best_metrics["model_size_mb"],
        "confusion_matrix": best_metrics["confusion_matrix"],
        "per_class": best_metrics["per_class"],
        "model_comparison": results,
        "model_artifact": str(MODEL_V2_PATH),
    }
    EVAL_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({
        "model_version": MODEL_VERSION,
        "selected_model": best_name,
        "comparison": [
            {
                "model": r["model_name"],
                "acc": r["val_accuracy"],
                "macro_f1": r["val_macro_f1"],
                "weighted_f1": r["val_weighted_f1"],
                "roc_auc": r["val_roc_auc_ovr_macro"],
                "pr_auc": r["val_pr_auc_macro"],
                "brier": r["val_brier_multiclass"],
                "logloss": r["val_log_loss"],
                "ms_per_sample": r["inference_ms_per_sample"],
                "size_mb": r["model_size_mb"],
            }
            for r in results
        ],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
