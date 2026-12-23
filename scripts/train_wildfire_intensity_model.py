"""Compare lightweight wildfire intensity classifiers under strict temporal holdout.

Dataset: wildfire_multi_region_dataset.csv (15,500 rows, 2024–2025).
Split:   Train on year == 2024 (7,703 rows), Validate on year == 2025 (7,797 rows).
Leakage: `frp_mw` and derived FRP features are strictly EXCLUDED.
Models:  1. RandomForestClassifier (baseline)
         2. RandomForestClassifier (class_weight='balanced_subsample')
         3. ExtraTreesClassifier (class_weight='balanced')
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

SOURCE_CSV = Path(
    r"E:\OotyHacks2026\docs-and-assets\sample_data\fire_data\wildfire_multi_region_dataset.csv"
)
OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "models"
MODEL_PATH = OUT_DIR / "wildfire_intensity_rf.joblib"
EVAL_PATH = OUT_DIR / "wildfire_intensity_eval.json"


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    # Saturation vapor pressure (Tetens formula, kPa) & Vapor Pressure Deficit proxy
    es = 0.6108 * np.exp((17.27 * out["temp_max_c"]) / (out["temp_max_c"] + 237.3))
    out["vpd_kpa"] = es * (1.0 - out["humidity_pct"].clip(0, 100) / 100.0)
    out["temp_humidity_ratio"] = out["temp_max_c"] / (out["humidity_pct"].clip(lower=1.0))
    out["month_sin"] = np.sin(2 * math.pi * out["month"] / 12.0)
    out["month_cos"] = np.cos(2 * math.pi * out["month"] / 12.0)
    return out


def evaluate_model(name: str, estimator, pre, X_train, y_train, X_val, y_val, labels: list[str]):
    pipe = Pipeline([("pre", pre), ("clf", estimator)])
    pipe.fit(X_train, y_train)
    preds = pipe.predict(X_val)
    report = classification_report(y_val, preds, output_dict=True, zero_division=0)
    metrics = {
        "model_name": name,
        "val_accuracy": round(float(accuracy_score(y_val, preds)), 4),
        "val_macro_f1": round(float(f1_score(y_val, preds, average="macro", zero_division=0)), 4),
        "val_weighted_f1": round(float(f1_score(y_val, preds, average="weighted", zero_division=0)), 4),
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
    return pipe, metrics


def main() -> int:
    df = engineer_features(pd.read_csv(SOURCE_CSV))
    num_features = [
        "temp_max_c",
        "wind_max_kmh",
        "precip_mm",
        "humidity_pct",
        "brightness_k",
        "vpd_kpa",
        "temp_humidity_ratio",
        "month_sin",
        "month_cos",
    ]
    cat_features = ["region", "fire_type", "season", "daynight", "confidence"]
    target = "fire_intensity"

    train_df = df[df["year"] == 2024].copy()
    val_df = df[df["year"] == 2025].copy()
    X_train, y_train = train_df[num_features + cat_features], train_df[target]
    X_val, y_val = val_df[num_features + cat_features], val_df[target]
    labels = sorted(y_train.unique().tolist())

    candidates = [
        (
            "rf_baseline",
            RandomForestClassifier(
                n_estimators=180, max_depth=16, min_samples_leaf=2, random_state=42, n_jobs=-1
            ),
        ),
        (
            "rf_balanced_subsample",
            RandomForestClassifier(
                n_estimators=180,
                max_depth=14,
                min_samples_leaf=3,
                class_weight="balanced_subsample",
                random_state=42,
                n_jobs=-1,
            ),
        ),
        (
            "extra_trees_balanced",
            ExtraTreesClassifier(
                n_estimators=220,
                max_depth=16,
                min_samples_leaf=3,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1,
            ),
        ),
    ]

    results = []
    best_pipe = None
    best_metrics = None

    for name, est in candidates:
        pre = ColumnTransformer([
            ("num", "passthrough", num_features),
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_features),
        ])
        pipe, m = evaluate_model(name, est, pre, X_train, y_train, X_val, y_val, labels)
        results.append(m)
        if best_metrics is None or m["val_macro_f1"] > best_metrics["val_macro_f1"]:
            best_pipe = pipe
            best_metrics = m

    # Top feature importances from best model
    feature_names = best_pipe.named_steps["pre"].get_feature_names_out().tolist()
    importances = best_pipe.named_steps["clf"].feature_importances_
    top_features = sorted(
        [
            {"feature": fname, "importance": round(float(imp), 4)}
            for fname, imp in zip(feature_names, importances)
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )[:10]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_pipe, MODEL_PATH)

    summary = {
        "selected_model": best_metrics["model_name"],
        "selection_criterion": "highest val_macro_f1 on strict 2025 temporal holdout",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "source_dataset": str(SOURCE_CSV),
        "split_strategy": "strict_temporal_holdout (train=2024, val=2025)",
        "train_rows": int(len(train_df)),
        "val_rows": int(len(val_df)),
        "numeric_features": num_features,
        "categorical_features": cat_features,
        "frp_mw_excluded_to_avoid_target_leakage": True,
        "labels": labels,
        "val_accuracy": best_metrics["val_accuracy"],
        "val_macro_f1": best_metrics["val_macro_f1"],
        "val_weighted_f1": best_metrics["val_weighted_f1"],
        "confusion_matrix": best_metrics["confusion_matrix"],
        "per_class": best_metrics["per_class"],
        "top_features": top_features,
        "model_comparison": results,
        "model_artifact": str(MODEL_PATH),
    }
    EVAL_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({
        "selected_model": summary["selected_model"],
        "comparison": [
            {
                "model": r["model_name"],
                "accuracy": r["val_accuracy"],
                "macro_f1": r["val_macro_f1"],
                "weighted_f1": r["val_weighted_f1"],
                "low_f1": r["per_class"]["Low"]["f1_score"],
                "extreme_f1": r["per_class"]["Extreme"]["f1_score"],
            }
            for r in results
        ],
        "top_5_features": top_features[:5],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
