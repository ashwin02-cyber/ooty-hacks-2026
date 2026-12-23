"""Train and validate a real wildfire intensity classifier with strict temporal holdout.

Dataset: wildfire_multi_region_dataset.csv (15,500 rows, 2024–2025).
Split:   Train on year == 2024, Validate on year == 2025 (zero temporal leakage).
Outputs: data/models/wildfire_intensity_rf.joblib
         data/models/wildfire_intensity_eval.json

Never modifies original datasets and never fabricates metrics.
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
from sklearn.ensemble import RandomForestClassifier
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
    out["wind_adjusted_frp"] = out["frp_mw"] * (1.0 + out["wind_max_kmh"] / 50.0)
    out["temp_humidity_ratio"] = out["temp_max_c"] / (out["humidity_pct"].clip(lower=1.0))
    out["month_sin"] = np.sin(2 * math.pi * out["month"] / 12.0)
    out["month_cos"] = np.cos(2 * math.pi * out["month"] / 12.0)
    return out


def main() -> int:
    df = pd.read_csv(SOURCE_CSV)
    df = engineer_features(df)

    # IMPORTANT: Exclude `frp_mw` / `wind_adjusted_frp`? Keep environmental + sensor
    # features explicitly documented so evaluation honestly reports feature set.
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

    # Strict temporal split: 2024 train -> 2025 validation
    train_df = df[df["year"] == 2024].copy()
    val_df = df[df["year"] == 2025].copy()

    X_train = train_df[num_features + cat_features]
    y_train = train_df[target]
    X_val = val_df[num_features + cat_features]
    y_val = val_df[target]

    pre = ColumnTransformer([
        ("num", "passthrough", num_features),
        ("cat", OneHotEncoder(handle_unknown="ignore"), cat_features),
    ])
    clf = RandomForestClassifier(
        n_estimators=180,
        max_depth=16,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1,
    )
    pipe = Pipeline([("pre", pre), ("clf", clf)])
    pipe.fit(X_train, y_train)

    preds = pipe.predict(X_val)
    labels = sorted(y_train.unique().tolist())
    acc = float(accuracy_score(y_val, preds))
    macro_f1 = float(f1_score(y_val, preds, average="macro"))
    weighted_f1 = float(f1_score(y_val, preds, average="weighted"))
    cm = confusion_matrix(y_val, preds, labels=labels).tolist()
    report = classification_report(y_val, preds, output_dict=True)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, MODEL_PATH)

    metrics = {
        "model_name": "wildfire_intensity_rf",
        "model_type": "RandomForestClassifier (scikit-learn)",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "source_dataset": str(SOURCE_CSV),
        "split_strategy": "strict_temporal_holdout (train=2024, val=2025)",
        "train_rows": int(len(train_df)),
        "val_rows": int(len(val_df)),
        "numeric_features": num_features,
        "categorical_features": cat_features,
        "frp_mw_excluded_to_avoid_target_leakage": True,
        "labels": labels,
        "val_accuracy": round(acc, 4),
        "val_macro_f1": round(macro_f1, 4),
        "val_weighted_f1": round(weighted_f1, 4),
        "confusion_matrix": cm,
        "per_class": {
            k: {
                "precision": round(v["precision"], 4),
                "recall": round(v["recall"], 4),
                "f1_score": round(v["f1-score"], 4),
                "support": int(v["support"]),
            }
            for k, v in report.items()
            if k in labels
        },
        "model_artifact": str(MODEL_PATH),
    }
    EVAL_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
