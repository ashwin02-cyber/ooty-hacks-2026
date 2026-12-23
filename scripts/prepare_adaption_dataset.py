"""Prepare a FIRELINE Adaptive Data instruction dataset from wildfire_multi_region_dataset.csv.

Strictly local and zero-credit:
- Never modifies original datasets.
- Never includes blind evaluation labels (BLIND01 / BLIND02).
- Never prints or logs ADAPTION_API_KEY.
- Does NOT launch credit-consuming Adaption operations unless explicitly invoked with --run.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

SOURCE_CSV = Path(
    r"E:\OotyHacks2026\docs-and-assets\sample_data\fire_data\wildfire_multi_region_dataset.csv"
)
OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "adaption_prepared"
OUT_CSV = OUT_DIR / "fireline_adaptive_data_prepared.csv"
OUT_META = OUT_DIR / "preparation_metadata.json"

MAX_ROWS = 500


def build_prepared_dataset(source_path: Path = SOURCE_CSV, max_rows: int = MAX_ROWS) -> dict:
    df = pd.read_csv(source_path)
    # Stratified sample by fire_intensity so all severity classes are balanced
    sample_parts = []
    groups = list(df.groupby("fire_intensity"))
    per_group = max(1, max_rows // max(1, len(groups)))
    for _, grp in groups:
        n = min(len(grp), per_group)
        sample_parts.append(grp.sample(n=n, random_state=42))
    sample = pd.concat(sample_parts, ignore_index=True).head(max_rows)

    rows = []
    for _, r in sample.iterrows():
        prompt = (
            f"Assess wildfire intensity and recommended operational posture for a "
            f"{r['fire_type']} event in {r['region']} ({r['country']}) during {r['season']} "
            f"(temp={r['temp_max_c']}C, wind={r['wind_max_kmh']}km/h, "
            f"precip={r['precip_mm']}mm, humidity={r['humidity_pct']}%, "
            f"brightness={r['brightness_k']}K, FRP={r['frp_mw']}MW, "
            f"satellite={r['satellite']}/{r['instrument']}, confidence={r['confidence']})."
        )
        response = (
            f"Intensity classification: {r['fire_intensity']}. "
            f"Key drivers: FRP {r['frp_mw']} MW, brightness {r['brightness_k']} K, "
            f"temperature {r['temp_max_c']} C, wind {r['wind_max_kmh']} km/h, "
            f"humidity {r['humidity_pct']}%. "
            f"Satellite confidence: {r['confidence']} ({r['daynight']} pass)."
        )
        rows.append({
            "prompt": prompt,
            "response": response,
            "region": r["region"],
            "fire_intensity": r["fire_intensity"],
            "confidence": r["confidence"],
        })

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_df = pd.DataFrame(rows)
    out_df.to_csv(OUT_CSV, index=False, encoding="utf-8")

    meta = {
        "source_file": str(source_path),
        "source_rows": int(len(df)),
        "prepared_file": str(OUT_CSV),
        "prepared_rows": int(len(out_df)),
        "columns": list(out_df.columns),
        "column_mapping": {"prompt": "prompt", "response": "response"},
        "training_type": "instruction_dataset",
        "intensity_distribution": {
            str(k): int(v) for k, v in out_df["fire_intensity"].value_counts().items()
        },
        "contains_blind_labels": False,
        "api_key_configured": bool(os.environ.get("ADAPTION_API_KEY", "").strip()),
        "sdk_version": "0.21.0",
        "note": "Prepared locally with zero Adaption credit consumption.",
    }
    OUT_META.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


if __name__ == "__main__":
    result = build_prepared_dataset()
    print(json.dumps(result, indent=2))
