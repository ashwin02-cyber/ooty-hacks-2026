"""FIRELINE Dataset Engineering, Augmentation & Synthetic Wildfire Generator.

Strictly separates:
1. Real dataset audit & cleaning (`wildfire_multi_region_dataset.csv`, 15,500 rows)
2. Read-only audit of Adaption AI enriched export (`adapted_fireline_500.csv`, 500 rows)
3. Reproducible physically consistent synthetic wildfire data (`seed=42`, 2,000 rows)

Never modifies original datasets. Never mixes synthetic records into temporal validation.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REAL_CSV = Path(
    r"E:\OotyHacks2026\docs-and-assets\sample_data\fire_data\wildfire_multi_region_dataset.csv"
)
ADAPTION_CSV = ROOT / "data" / "adaption_cache" / "adapted_fireline_500.csv"
OUT_DIR = ROOT / "data" / "synthetic"
REPORT_PATH = ROOT / "data" / "models" / "dataset_engineering_report.json"

CLEANED_CSV = OUT_DIR / "wildfire_real_cleaned.csv"
SYNTH_CSV = OUT_DIR / "wildfire_synthetic_2000.csv"

NUMERIC_COLS = ["temp_max_c", "wind_max_kmh", "precip_mm", "humidity_pct", "brightness_k"]
INTENSITY_LABELS = ["Low", "Moderate", "High", "Extreme"]
REGIONS = [
    "South_Asia",
    "South_America",
    "Southeast_Asia",
    "Sub_Saharan_Africa",
    "Mediterranean",
    "North_America",
    "Australia",
]
SEASONS = ["Winter", "Spring", "Summer", "Autumn"]
DAYNIGHT_VALUES = ["D", "N"]
CONFIDENCE_VALUES = ["low", "nominal", "high"]
FIRE_TYPES = ["vegetation", "other_static", "volcano", "offshore"]


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    temp = out["temp_max_c"].clip(-30.0, 60.0)
    hum = out["humidity_pct"].clip(1.0, 100.0)
    es = 0.6108 * np.exp((17.27 * temp) / (temp + 237.3))
    out["vpd_kpa"] = es * (1.0 - hum / 100.0)
    out["temp_humidity_ratio"] = temp / hum
    out["wind_vpd_interaction"] = out["wind_max_kmh"].clip(0.0, 150.0) * out["vpd_kpa"]
    out["dryness_index"] = out["vpd_kpa"] / (1.0 + out["precip_mm"].clip(lower=0.0))
    out["month_sin"] = np.sin(2.0 * math.pi * out["month"] / 12.0)
    out["month_cos"] = np.cos(2.0 * math.pi * out["month"] / 12.0)
    return out


def compute_iqr_outliers(df: pd.DataFrame, cols: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for c in cols:
        if c not in df.columns:
            continue
        q1 = float(df[c].quantile(0.25))
        q3 = float(df[c].quantile(0.75))
        iqr = q3 - q1
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        counts[c] = int(((df[c] < lo) | (df[c] > hi)).sum())
    return counts


def audit_real_dataset(path: Path) -> tuple[pd.DataFrame, dict]:
    raw = pd.read_csv(path)
    raw_rows = int(len(raw))
    null_before = {k: int(v) for k, v in raw.isna().sum().items() if v > 0}
    dups_before = int(raw.duplicated().sum())

    # Deterministic cleaning (impute medians for numeric, drop exact duplicates)
    cleaned = raw.drop_duplicates().copy()
    for col in NUMERIC_COLS:
        if col in cleaned.columns and cleaned[col].isna().any():
            cleaned[col] = cleaned[col].fillna(cleaned[col].median())
    # Clip physically impossible sensor bounds without discarding valid extremes
    cleaned["humidity_pct"] = cleaned["humidity_pct"].clip(0.0, 100.0)
    cleaned["precip_mm"] = cleaned["precip_mm"].clip(lower=0.0)
    cleaned["wind_max_kmh"] = cleaned["wind_max_kmh"].clip(lower=0.0)

    cleaned = engineer_features(cleaned)
    class_counts = {k: int(v) for k, v in cleaned["fire_intensity"].value_counts().sort_index().items()}
    total = max(1, len(cleaned))
    imbalance_ratio = round(max(class_counts.values()) / max(1, min(class_counts.values())), 3)

    corr_matrix = (
        cleaned[NUMERIC_COLS + ["vpd_kpa", "temp_humidity_ratio", "dryness_index"]]
        .corr()
        .round(4)
        .to_dict()
    )

    profile = {
        "source_path": str(path),
        "raw_rows": raw_rows,
        "cleaned_rows": int(len(cleaned)),
        "duplicates_removed": dups_before,
        "nulls_before": null_before,
        "nulls_after": {k: int(v) for k, v in cleaned.isna().sum().items() if v > 0},
        "iqr_outlier_counts": compute_iqr_outliers(cleaned, NUMERIC_COLS),
        "class_distribution": class_counts,
        "class_proportions": {k: round(v / total, 4) for k, v in class_counts.items()},
        "imbalance_ratio_max_to_min": imbalance_ratio,
        "years": sorted(int(y) for y in cleaned["year"].unique().tolist()),
        "year_counts": {str(int(k)): int(v) for k, v in cleaned["year"].value_counts().sort_index().items()},
        "correlations": corr_matrix,
        "frp_mw_excluded_from_features": True,
    }
    return cleaned, profile


def audit_adaption_dataset(path: Path) -> dict:
    if not path.is_file():
        return {"available": False, "path": str(path)}
    df = pd.read_csv(path)
    return {
        "available": True,
        "path": str(path),
        "rows": int(len(df)),
        "columns": list(df.columns),
        "null_counts": {k: int(v) for k, v in df.isna().sum().items()},
        "duplicate_prompts": int(df["prompt"].duplicated().sum()) if "prompt" in df.columns else None,
        "enhanced_completion_non_empty": int((df["enhanced_completion"].fillna("").astype(str).str.strip() != "").sum())
        if "enhanced_completion" in df.columns
        else 0,
        "enhanced_prompt_non_empty": int((df["enhanced_prompt"].fillna("").astype(str).str.strip() != "").sum())
        if "enhanced_prompt" in df.columns
        else 0,
        "note": (
            "Adaption AI output is text-enrichment data (instruction completions), NOT numeric "
            "tabular feature fine-tuning. Never conflated with model weight updates."
        ),
    }


def generate_synthetic_wildfire_data(n_rows: int = 2000, seed: int = 42) -> tuple[pd.DataFrame, dict]:
    """Generate physically consistent, stratified synthetic wildfire records."""
    rng = np.random.default_rng(seed)
    per_class = n_rows // len(INTENSITY_LABELS)
    rows = []

    # Physically plausible intensity-conditioned distributions
    params = {
        "Low":      dict(temp=(19.0, 5.0), hum=(62.0, 13.0), wind=(11.0, 4.5), precip=(4.5, 3.5), bright=(308.0, 8.0), veg=(0.45, 0.14), moist=(0.55, 0.12), slope=(8.0, 5.0), rel=(0.88, 0.08)),
        "Moderate": dict(temp=(26.0, 5.0), hum=(44.0, 12.0), wind=(18.0, 6.0), precip=(1.8, 2.0), bright=(321.0, 10.0), veg=(0.62, 0.14), moist=(0.38, 0.10), slope=(14.0, 7.0), rel=(0.84, 0.10)),
        "High":     dict(temp=(33.0, 5.0), hum=(28.0, 10.0), wind=(28.0, 8.0), precip=(0.5, 0.8), bright=(338.0, 12.0), veg=(0.76, 0.11), moist=(0.24, 0.08), slope=(21.0, 8.0), rel=(0.79, 0.12)),
        "Extreme":  dict(temp=(40.0, 4.5), hum=(16.0, 7.0),  wind=(40.0, 9.5), precip=(0.1, 0.25), bright=(362.0, 16.0), veg=(0.88, 0.08), moist=(0.13, 0.05), slope=(28.0, 9.0), rel=(0.74, 0.14)),
    }
    stages = ["ignition", "active_growth", "peak_spread", "containment", "mopping_up"]
    interventions = ["none", "ground_crew", "water_tanker", "dozer_line", "aerial_drop"]

    for label in INTENSITY_LABELS:
        p = params[label]
        temp = np.clip(rng.normal(p["temp"][0], p["temp"][1], per_class), 2.0, 52.0)
        # Enforce inverse temperature-humidity relationship
        hum = np.clip(rng.normal(p["hum"][0], p["hum"][1], per_class) - 0.35 * (temp - p["temp"][0]), 5.0, 98.0)
        wind = np.clip(rng.normal(p["wind"][0], p["wind"][1], per_class), 0.5, 95.0)
        precip = np.clip(rng.exponential(p["precip"][0], per_class), 0.0, 40.0)
        bright = np.clip(rng.normal(p["bright"][0], p["bright"][1], per_class), 290.0, 420.0)
        veg = np.clip(rng.normal(p["veg"][0], p["veg"][1], per_class), 0.05, 1.0)
        moist = np.clip(rng.normal(p["moist"][0], p["moist"][1], per_class), 0.03, 0.95)
        slope = np.clip(rng.normal(p["slope"][0], p["slope"][1], per_class), 0.0, 55.0)
        elev = np.clip(rng.normal(1450.0, 480.0, per_class), 100.0, 3200.0)
        rel = np.clip(rng.normal(p["rel"][0], p["rel"][1], per_class), 0.2, 1.0)
        month = rng.integers(1, 13, per_class)

        for i in range(per_class):
            rows.append({
                "source": "synthetic_generated",
                "seed": seed,
                "year": 2024,  # Strictly isolated from 2025 real temporal holdout
                "month": int(month[i]),
                "temp_max_c": round(float(temp[i]), 2),
                "wind_max_kmh": round(float(wind[i]), 2),
                "precip_mm": round(float(precip[i]), 2),
                "humidity_pct": round(float(hum[i]), 2),
                "brightness_k": round(float(bright[i]), 2),
                "vegetation_density": round(float(veg[i]), 3),
                "fuel_moisture": round(float(moist[i]), 3),
                "slope_deg": round(float(slope[i]), 2),
                "elevation_m": round(float(elev[i]), 1),
                "sensor_reliability": round(float(rel[i]), 3),
                "propagation_stage": str(rng.choice(stages)),
                "intervention_type": str(rng.choice(interventions)),
                "region": str(rng.choice(REGIONS)),
                "fire_type": str(rng.choice(FIRE_TYPES, p=[0.90, 0.05, 0.02, 0.03])),
                "season": SEASONS[(int(month[i]) - 1) // 3],
                "daynight": str(rng.choice(DAYNIGHT_VALUES, p=[0.65, 0.35])),
                "confidence": str(rng.choice(CONFIDENCE_VALUES, p=[0.12, 0.56, 0.32])),
                "fire_intensity": label,
            })

    synth_df = engineer_features(pd.DataFrame(rows))
    meta = {
        "rows": int(len(synth_df)),
        "seed": seed,
        "source_tag": "synthetic_generated",
        "class_distribution": {k: int(v) for k, v in synth_df["fire_intensity"].value_counts().sort_index().items()},
        "strictly_isolated_from_2025_holdout": True,
        "warning": "Synthetic records are NEVER presented as real-world wildfire observations.",
    }
    return synth_df, meta


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    cleaned_real, real_profile = audit_real_dataset(REAL_CSV)
    cleaned_real.to_csv(CLEANED_CSV, index=False)

    adaption_profile = audit_adaption_dataset(ADAPTION_CSV)
    synth_df, synth_meta = generate_synthetic_wildfire_data(n_rows=2000, seed=42)
    synth_df.to_csv(SYNTH_CSV, index=False)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "real_dataset": real_profile,
        "adaption_enriched_dataset": adaption_profile,
        "synthetic_dataset": synth_meta,
        "artifacts": {
            "cleaned_real_csv": str(CLEANED_CSV),
            "synthetic_csv": str(SYNTH_CSV),
        },
        "engineered_features": [
            "vpd_kpa",
            "temp_humidity_ratio",
            "wind_vpd_interaction",
            "dryness_index",
            "month_sin",
            "month_cos",
        ],
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({
        "real_cleaned_rows": real_profile["cleaned_rows"],
        "duplicates_removed": real_profile["duplicates_removed"],
        "imbalance_ratio": real_profile["imbalance_ratio_max_to_min"],
        "synthetic_rows": synth_meta["rows"],
        "adaption_rows": adaption_profile.get("rows"),
        "report": str(REPORT_PATH),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
