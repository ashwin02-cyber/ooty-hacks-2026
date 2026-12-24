"""Official PS1 THE BLACKOUT Wind-Shift Dataset Loader & Checkpoint Evaluator.

Reads directly from `PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip` (never mutates archive):
- Strictly enforces `available_step <= cutoff_step` on both thermal and weather packets.
- Normalizes thermal units (`pct` -> /100, `fraction` -> raw) and weather speed units (`km/h` -> /3.6 m/s).
- Rejects sentinel `-999`, out-of-range thermal values, invalid wind directions (<0 or >360),
  invalid humidities (<0 or >100), and duplicate `packet_id` entries.
- Evaluates `CAL01` against `calibration_truth.csv` (Brier, Log Loss, Precision, Recall, F1).
- Generates causal checkpoint predictions for `BLIND01` and `BLIND02` with zero blind-label access.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import zipfile
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from backend.services.blackout import (
    GRID_SIZE,
    SensorPacket,
    reconstruct_blackout_state,
    score_blackout_predictions,
)

ROOT = Path(__file__).resolve().parents[2]
OFFICIAL_ZIP_PATH = ROOT / "PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip"
OFFICIAL_EVAL_REPORT_PATH = ROOT / "data" / "models" / "blackout_official_eval.json"


def cell_id_to_rc(cell_id: str) -> tuple[int, int]:
    idx = int(str(cell_id).strip().lstrip("Cc"))
    return idx // GRID_SIZE, idx % GRID_SIZE


def official_zip_available(zip_path: Path | None = None) -> bool:
    p = zip_path or OFFICIAL_ZIP_PATH
    return p.is_file()


@lru_cache(maxsize=2)
def _load_archive_tables(zip_path_str: str) -> dict[str, Any]:
    path = Path(zip_path_str)
    raw_bytes = path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
        tables = {
            "sha256": sha256,
            "bytes": len(raw_bytes),
            "catalog": pd.read_csv(io.BytesIO(zf.read("scenario_catalog.csv"))),
            "checkpoints": pd.read_csv(io.BytesIO(zf.read("checkpoints.csv"))),
            "sources": pd.read_csv(io.BytesIO(zf.read("sensor_sources.csv"))),
            "resources": pd.read_csv(io.BytesIO(zf.read("core_reference/resources.csv"))),
            "terrain": pd.read_csv(io.BytesIO(zf.read("core_reference/terrain.csv"))),
            "thermal": pd.read_csv(io.BytesIO(zf.read("thermal_packets.csv"))),
            "weather": pd.read_csv(io.BytesIO(zf.read("weather_packets.csv"))),
            "cal_truth": pd.read_csv(io.BytesIO(zf.read("calibration_truth.csv"))),
        }
    return tables


def _extract_wind_at_checkpoint(
    weather_df: pd.DataFrame,
    scenario_id: str,
    cutoff_step: int,
) -> tuple[float, float, dict[str, int]]:
    sub = weather_df[weather_df["scenario_id"] == scenario_id]
    total = int(len(sub))
    avail = sub[sub["available_step"] <= cutoff_step]
    future_blocked = total - int(len(avail))

    seen_ids: set[str] = set()
    speeds_mps: list[float] = []
    dirs_deg: list[float] = []
    dups = 0
    invalid = 0

    for row in avail.itertuples(index=False):
        pid = str(row.packet_id)
        if pid in seen_ids:
            dups += 1
            continue
        seen_ids.add(pid)

        ws = getattr(row, "wind_speed", None)
        wd = getattr(row, "wind_from_deg", None)
        hum = getattr(row, "humidity_pct", None)
        unit = str(getattr(row, "speed_unit", "m/s")).strip().lower()

        if wd is not None and not pd.isna(wd):
            if not math.isfinite(float(wd)) or float(wd) < 0.0 or float(wd) > 360.0:
                invalid += 1
                continue
        if hum is not None and not pd.isna(hum):
            if not math.isfinite(float(hum)) or float(hum) < 0.0 or float(hum) > 100.0:
                invalid += 1
                continue
        if ws is not None and not pd.isna(ws) and math.isfinite(float(ws)) and float(ws) >= 0.0:
            ws_mps = float(ws) / 3.6 if unit == "km/h" else float(ws)
            speeds_mps.append(ws_mps)
        if wd is not None and not pd.isna(wd) and math.isfinite(float(wd)):
            # Official weather uses wind_from_deg; spread travels toward (wind_from_deg + 180) % 360
            dirs_deg.append((float(wd) + 180.0) % 360.0)

    wind_speed = round(sum(speeds_mps[-12:]) / len(speeds_mps[-12:]), 2) if speeds_mps else 5.0
    wind_dir = round(sum(dirs_deg[-12:]) / len(dirs_deg[-12:]), 1) if dirs_deg else 90.0
    stats = {
        "total_weather_packets": total,
        "future_weather_blocked": future_blocked,
        "duplicate_weather_ignored": dups,
        "invalid_weather_rejected": invalid,
        "valid_wind_samples": len(speeds_mps),
    }
    return wind_speed, wind_dir, stats


def _build_thermal_packets(
    thermal_df: pd.DataFrame,
    scenario_id: str,
    cutoff_step: int,
    burnable_map: dict[tuple[int, int], bool],
) -> tuple[list[SensorPacket], dict[str, int]]:
    sub = thermal_df[thermal_df["scenario_id"] == scenario_id]
    packets: list[SensorPacket] = []
    null_thermal = 0
    out_of_range_thermal = 0
    non_burnable_skipped = 0

    for row in sub.itertuples(index=False):
        r, c = cell_id_to_rc(row.cell_id)
        avail = int(row.available_step)
        ev = int(row.event_step)
        raw_val = getattr(row, "thermal_value", None)
        unit = str(getattr(row, "thermal_unit", "fraction")).strip().lower()
        qhint = float(getattr(row, "quality_hint", 0.5))
        conf = max(0.05, min(1.0, qhint if math.isfinite(qhint) else 0.5))

        if raw_val is None or pd.isna(raw_val) or not math.isfinite(float(raw_val)):
            null_thermal += 1
            # Pass implausible sentinel so filter_available_packets tracks sensor degradation when <= cutoff
            if avail <= cutoff_step:
                packets.append(
                    SensorPacket(
                        packet_id=str(row.packet_id),
                        sensor_id=str(row.source_id),
                        row=r,
                        col=c,
                        event_step=ev,
                        available_step=avail,
                        reported_state="invalid_null",
                        confidence=conf,
                    )
                )
            continue

        val = float(raw_val)
        norm = val / 100.0 if unit == "pct" else val
        if norm < 0.0 or norm > 1.0:
            out_of_range_thermal += 1
            if avail <= cutoff_step:
                packets.append(
                    SensorPacket(
                        packet_id=str(row.packet_id),
                        sensor_id=str(row.source_id),
                        row=r,
                        col=c,
                        event_step=ev,
                        available_step=avail,
                        reported_state="implausible_sentinel",
                        confidence=conf,
                    )
                )
            continue

        if not burnable_map.get((r, c), True):
            non_burnable_skipped += 1
            state = "non_fuel"
        else:
            state = "burning" if norm >= 0.42 else "unburned"

        packets.append(
            SensorPacket(
                packet_id=str(row.packet_id),
                sensor_id=str(row.source_id),
                row=r,
                col=c,
                event_step=ev,
                available_step=avail,
                reported_state=state,
                confidence=conf,
            )
        )

    return packets, {
        "total_thermal_rows": int(len(sub)),
        "null_thermal_values": null_thermal,
        "out_of_range_thermal_values": out_of_range_thermal,
        "non_burnable_observations": non_burnable_skipped,
    }


def _score_f1(precision: float, recall: float) -> float:
    return round((2.0 * precision * recall) / (precision + recall), 4) if (precision + recall) > 0 else 0.0


def evaluate_official_checkpoint(
    scenario_id: str,
    cutoff_step: int,
    *,
    zip_path: Path | None = None,
) -> dict[str, Any]:
    path = zip_path or OFFICIAL_ZIP_PATH
    if not path.is_file():
        raise FileNotFoundError(f"Official BLACKOUT archive not found: {path}")

    tables = _load_archive_tables(str(path))
    scenario_id = str(scenario_id).upper().strip()
    cat_row = tables["catalog"][tables["catalog"]["scenario_id"] == scenario_id]
    if cat_row.empty:
        raise ValueError(f"Unknown scenario_id: {scenario_id}")
    split = str(cat_row.iloc[0]["split"])

    cp_row = tables["checkpoints"][
        (tables["checkpoints"]["scenario_id"] == scenario_id)
        & (tables["checkpoints"]["cutoff_step"] == int(cutoff_step))
    ]
    if cp_row.empty:
        valid_steps = sorted(
            int(x) for x in tables["checkpoints"][tables["checkpoints"]["scenario_id"] == scenario_id]["cutoff_step"]
        )
        raise ValueError(f"Invalid cutoff_step={cutoff_step} for {scenario_id}. Valid: {valid_steps}")

    # Terrain burnable mask
    terrain_dedup = tables["terrain"].drop_duplicates(subset=["cell_id"])
    burnable_map: dict[tuple[int, int], bool] = {}
    for row in terrain_dedup.itertuples(index=False):
        r, c = cell_id_to_rc(row.cell_id)
        burnable_map[(r, c)] = str(row.land_cover).strip().lower() not in {"water", "rock", "barren", "urban"}

    # Containment units from core_reference/resources.csv
    units = []
    for row in tables["resources"].itertuples(index=False):
        ur, uc = cell_id_to_rc(row.start_cell)
        units.append({
            "unit_id": str(row.unit_id),
            "row": ur,
            "col": uc,
            "status": "available",
            "cooldown_remaining": 0,
            "capacity_cells": int(row.capacity_cells),
            "speed_m_per_min": int(row.speed_m_per_min),
        })

    wind_speed, wind_dir, weather_stats = _extract_wind_at_checkpoint(
        tables["weather"], scenario_id, int(cutoff_step)
    )
    packets, thermal_stats = _build_thermal_packets(
        tables["thermal"], scenario_id, int(cutoff_step), burnable_map
    )

    result = reconstruct_blackout_state(
        packets=packets,
        current_step=int(cutoff_step),
        units=units,
        wind_speed_mps=wind_speed,
        wind_direction_deg=wind_dir,
        dataset_label=f"OFFICIAL_{scenario_id}",
        spread_rate_scale=0.22,
    )
    result["is_official_dataset"] = True
    result["is_synthetic_benchmark"] = False
    result["scenario_id"] = scenario_id
    result["split"] = split
    result["archive_sha256"] = tables["sha256"]
    result["weather_stats"] = weather_stats
    result["thermal_stats"] = thermal_stats
    result["valid_checkpoints"] = [18, 30, 42, 54, 66]

    # Calibration ground-truth scoring ONLY for split == 'calibration' (CAL01)
    if split == "calibration":
        truth_df = tables["cal_truth"][
            (tables["cal_truth"]["scenario_id"] == scenario_id)
            & (tables["cal_truth"]["cutoff_step"] == int(cutoff_step))
        ]
        gt_burn: set[tuple[int, int]] = set()
        gt_aff: set[tuple[int, int]] = set()
        gt_n3: set[tuple[int, int]] = set()
        gt_n6: set[tuple[int, int]] = set()
        for row in truth_df.itertuples(index=False):
            r, c = cell_id_to_rc(row.cell_id)
            if int(row.burning_now) == 1:
                gt_burn.add((r, c))
            if int(row.affected_now) == 1:
                gt_aff.add((r, c))
            if int(row.new_affected_3) == 1:
                gt_n3.add((r, c))
            if int(row.new_affected_6) == 1:
                gt_n6.add((r, c))

        pg = result["probability_grids"]
        s_burn = score_blackout_predictions(pg["active_burning"], gt_burn, threshold=0.5)
        s_aff = score_blackout_predictions(pg["cumulative_affected"], gt_aff, threshold=0.5)
        s_n3 = score_blackout_predictions(pg["newly_affected_30m"], gt_n3, threshold=0.15)
        s_n6 = score_blackout_predictions(pg["newly_affected_60m"], gt_n6, threshold=0.15)
        for s in (s_burn, s_aff, s_n3, s_n6):
            s["f1_score"] = _score_f1(s["precision"], s["recall"])
        result["calibration_metrics"] = {
            "truth_available": True,
            "truth_rows_evaluated": int(len(truth_df)),
            "burning_now": s_burn,
            "affected_now": s_aff,
            "new_affected_30m": s_n3,
            "new_affected_60m": s_n6,
        }
    else:
        result["calibration_metrics"] = {
            "truth_available": False,
            "reason": "Blind evaluation split (BLIND01/BLIND02 truth labels held out by organisers).",
        }

    return result


def run_all_official_checkpoints(zip_path: Path | None = None) -> dict[str, Any]:
    path = zip_path or OFFICIAL_ZIP_PATH
    tables = _load_archive_tables(str(path))
    per_scenario: dict[str, list[dict[str, Any]]] = {}

    for row in tables["checkpoints"].itertuples(index=False):
        sc = str(row.scenario_id)
        step = int(row.cutoff_step)
        res = evaluate_official_checkpoint(sc, step, zip_path=path)
        entry = {
            "cutoff_step": step,
            "cutoff_minute": int(row.cutoff_minute),
            "temporal_filter": res["temporal_filter"],
            "weather_stats": res["weather_stats"],
            "thermal_stats": res["thermal_stats"],
            "reconstruction_summary": res["reconstruction_summary"],
            "horizon_30m_cells": res["forecasts"]["horizon_30m"]["newly_affected_cells_ge_15pct"],
            "horizon_60m_cells": res["forecasts"]["horizon_60m"]["newly_affected_cells_ge_15pct"],
            "calibration_metrics": res["calibration_metrics"],
        }
        per_scenario.setdefault(sc, []).append(entry)

    # Aggregate CAL01 mean metrics across its 5 checkpoints
    cal_entries = per_scenario.get("CAL01", [])
    cal_summary = {}
    if cal_entries:
        for target in ("burning_now", "affected_now", "new_affected_30m", "new_affected_60m"):
            cal_summary[target] = {
                "mean_brier": round(sum(e["calibration_metrics"][target]["brier_score"] for e in cal_entries) / len(cal_entries), 6),
                "mean_log_loss": round(sum(e["calibration_metrics"][target]["log_loss"] for e in cal_entries) / len(cal_entries), 6),
                "mean_precision": round(sum(e["calibration_metrics"][target]["precision"] for e in cal_entries) / len(cal_entries), 4),
                "mean_recall": round(sum(e["calibration_metrics"][target]["recall"] for e in cal_entries) / len(cal_entries), 4),
                "mean_f1": round(sum(e["calibration_metrics"][target]["f1_score"] for e in cal_entries) / len(cal_entries), 4),
            }

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "archive_path": str(path),
        "archive_sha256": tables["sha256"],
        "archive_bytes": tables["bytes"],
        "checkpoints_evaluated": int(len(tables["checkpoints"])),
        "cal01_aggregate_metrics": cal_summary,
        "scenarios": per_scenario,
    }
    OFFICIAL_EVAL_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OFFICIAL_EVAL_REPORT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
