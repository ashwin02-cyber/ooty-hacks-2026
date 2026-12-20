"""
Reproducible data preprocessing, validation, and demo scenario loader
for The Fireline (64x64 grid, 100m x 100m cell resolution, 10-min timestep).

IMPORTANT:
- Never fabricates geographic coordinates, CRS, or measurements for missing
  organiser datasets.
- Missing organiser datasets are explicitly reported.
- Synthetic demo scenarios are clearly labelled with is_demo=True and
  data_source="synthetic_demo".
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from backend.config.settings import (
    CELL_SIZE_METERS,
    DATASET_SEARCH_DIRS,
    GRID_SIZE,
)
from backend.simulation.environment import EnvironmentManager
from backend.simulation.grid_manager import GridManager
from quality.dataset_audit.dataset_inspector import (
    SUPPORTED_EXTENSIONS,
    _load_dataframe,
    inspect_dataset,
)
from quality.grid_validation.grid_validator import validate_grid

EXPECTED_ENV_COLUMNS = (
    "elevation_m",
    "slope_degrees",
    "vegetation_density",
    "moisture",
    "wind_speed",
    "wind_direction_degrees",
)

# Column aliases mapped to canonical names
COLUMN_ALIASES: dict[str, str] = {
    "elev": "elevation_m",
    "elevation": "elevation_m",
    "elevation_meters": "elevation_m",
    "slope": "slope_degrees",
    "slope_deg": "slope_degrees",
    "veg": "vegetation_density",
    "vegetation": "vegetation_density",
    "fuel": "vegetation_density",
    "fuel_density": "vegetation_density",
    "fuel_moisture": "moisture",
    "moisture_pct": "moisture",
    "wind": "wind_speed",
    "wind_speed_ms": "wind_speed",
    "wind_speed_mps": "wind_speed",
    "wind_dir": "wind_direction_degrees",
    "wind_direction": "wind_direction_degrees",
    "wind_dir_deg": "wind_direction_degrees",
    "x": "x_m",
    "y": "y_m",
    "r": "row",
    "c": "col",
    "column": "col",
    "temp": "temperature_c",
    "temperature": "temperature_c",
    "rh": "humidity_pct",
    "humidity": "humidity_pct",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _safe_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def detect_organiser_datasets(search_dirs: Optional[list[str]] = None) -> dict[str, Any]:
    """Scan configured directories for organiser-provided dataset files."""
    dirs = search_dirs if search_dirs is not None else DATASET_SEARCH_DIRS
    found: list[dict[str, Any]] = []

    for d in dirs:
        root = Path(d)
        if not root.exists() or not root.is_dir():
            continue
        for file_path in sorted(root.rglob("*")):
            if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                found.append({
                    "path": str(file_path),
                    "name": file_path.name,
                    "format": file_path.suffix.lower().lstrip("."),
                    "size_bytes": int(file_path.stat().st_size),
                })

    return {
        "organiser_dataset_present": len(found) > 0,
        "searched_directories": dirs,
        "found_files": found,
        "status": (
            "datasets_found"
            if found
            else "missing_organiser_dataset"
        ),
        "message": (
            f"Found {len(found)} candidate dataset file(s)."
            if found
            else (
                "No organiser-provided core simulation dataset found in repository. "
                "Place CSV/TSV/JSON/JSONL/Parquet/XLSX files in docs-and-assets/dataset/ "
                "or docs-and-assets/sample_data/ to ingest real data. Synthetic demo "
                "scenarios are available only for labelled testing and demonstration."
            )
        ),
        "checked_at": _utc_now(),
    }


def _normalize_column_names(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    """Standardize column names using explicit alias mapping."""
    rename_map: dict[str, str] = {}
    existing_lower = {c.strip().lower() for c in df.columns}
    for col in df.columns:
        key = str(col).strip().lower()
        canonical = COLUMN_ALIASES.get(key)
        if canonical and canonical != col and canonical not in existing_lower:
            rename_map[col] = canonical
            existing_lower.add(canonical)
        elif key != col and key not in rename_map.values():
            rename_map[col] = key
    if rename_map:
        df = df.rename(columns=rename_map)
    return df, rename_map


def preprocess_dataset_file(
    file_path: str | Path,
    *,
    wind_speed_unit: str = "m/s",
    moisture_unit: str = "auto",
    vegetation_unit: str = "auto",
    slope_unit: str = "degrees",
    crs: Optional[str] = None,
    origin: Optional[dict[str, float]] = None,
    deduplicate_on: Optional[list[str]] = None,
) -> dict[str, Any]:
    """
    Reproducibly read, validate, normalize, and prepare a tabular wildfire dataset
    for mapping onto the 64x64 (100m x 100m) simulation grid.

    Returns a dictionary containing:
    - ok: bool
    - dataframe: cleaned pd.DataFrame (only when ok=True)
    - report: structured preprocessing audit report
    """
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return {
            "ok": False,
            "error": f"Dataset file not found: {path}",
            "code": "FILE_NOT_FOUND",
        }

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return {
            "ok": False,
            "error": f"Unsupported file format '{ext}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}",
            "code": "UNSUPPORTED_FORMAT",
        }

    raw_audit = inspect_dataset(path)
    if not raw_audit.get("ok"):
        return raw_audit

    df = _load_dataframe(path).copy()
    initial_rows = len(df)
    warnings: list[str] = []
    unit_conversions: list[str] = []

    # 1. Normalize column names
    df, renamed = _normalize_column_names(df)

    # 2. Preserve temporal columns if present
    temporal_columns = [
        c for c in df.columns
        if c in ("timestamp", "datetime", "date", "time", "step", "simulation_step")
    ]

    # 3. Clean duplicate rows
    exact_dups = int(df.duplicated().sum())
    if exact_dups > 0:
        df = df.drop_duplicates().reset_index(drop=True)
        warnings.append(f"Removed {exact_dups} exact duplicate row(s).")

    subset_dups = 0
    if deduplicate_on:
        valid_subset = [c for c in deduplicate_on if c in df.columns]
        if valid_subset:
            subset_dups = int(df.duplicated(subset=valid_subset).sum())
            if subset_dups > 0:
                df = df.drop_duplicates(subset=valid_subset, keep="first").reset_index(drop=True)
                warnings.append(
                    f"Removed {subset_dups} duplicate row(s) on key {valid_subset}."
                )
    elif {"row", "col"}.issubset(df.columns) and not temporal_columns:
        subset_dups = int(df.duplicated(subset=["row", "col"]).sum())
        if subset_dups > 0:
            df = df.drop_duplicates(subset=["row", "col"], keep="first").reset_index(drop=True)
            warnings.append(
                f"Removed {subset_dups} duplicate (row, col) coordinate row(s)."
            )

    # 4. Coerce numeric environmental/coordinate columns and replace infinities
    numeric_candidates = list(EXPECTED_ENV_COLUMNS) + [
        "row", "col", "x_m", "y_m", "temperature_c", "humidity_pct",
    ]
    missing_filled: dict[str, int] = {}
    for col in numeric_candidates:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            df[col] = df[col].replace([np.inf, -np.inf], np.nan)

    # 5. Unit conversions
    if "wind_speed" in df.columns:
        unit = wind_speed_unit.lower().strip()
        if unit in ("km/h", "kmh", "kph"):
            df["wind_speed"] = df["wind_speed"] / 3.6
            unit_conversions.append("wind_speed: km/h -> m/s (divided by 3.6)")
        elif unit == "mph":
            df["wind_speed"] = df["wind_speed"] * 0.44704
            unit_conversions.append("wind_speed: mph -> m/s (multiplied by 0.44704)")
        df["wind_speed"] = df["wind_speed"].clip(lower=0.0)

    if "moisture" in df.columns:
        m_max = df["moisture"].dropna().max() if df["moisture"].notna().any() else None
        if moisture_unit == "percent" or (
            moisture_unit == "auto" and m_max is not None and m_max > 1.0
        ):
            df["moisture"] = df["moisture"] / 100.0
            unit_conversions.append("moisture: percent (0-100) -> fraction (0-1)")
        df["moisture"] = df["moisture"].clip(lower=0.0, upper=1.0)

    if "vegetation_density" in df.columns:
        v_max = (
            df["vegetation_density"].dropna().max()
            if df["vegetation_density"].notna().any()
            else None
        )
        if vegetation_unit == "percent" or (
            vegetation_unit == "auto" and v_max is not None and v_max > 1.0
        ):
            df["vegetation_density"] = df["vegetation_density"] / 100.0
            unit_conversions.append("vegetation_density: percent (0-100) -> fraction (0-1)")
        df["vegetation_density"] = df["vegetation_density"].clip(lower=0.0, upper=1.0)

    if "slope_degrees" in df.columns:
        s_unit = slope_unit.lower().strip()
        if s_unit in ("radians", "rad"):
            df["slope_degrees"] = np.degrees(df["slope_degrees"])
            unit_conversions.append("slope_degrees: radians -> degrees")
        elif s_unit in ("percent", "pct"):
            df["slope_degrees"] = np.degrees(np.arctan(df["slope_degrees"] / 100.0))
            unit_conversions.append("slope_degrees: percent grade -> degrees")
        df["slope_degrees"] = df["slope_degrees"].clip(lower=0.0, upper=89.9)

    if "wind_direction_degrees" in df.columns:
        df["wind_direction_degrees"] = df["wind_direction_degrees"] % 360.0

    # 6. Feature engineering (derived environmental risk indicators when inputs exist)
    engineered_features: list[str] = []
    if {"moisture", "vegetation_density"}.issubset(df.columns):
        df["dry_fuel_index"] = (
            df["vegetation_density"].fillna(0.0) * (1.0 - df["moisture"].fillna(0.5))
        ).clip(0.0, 1.0)
        engineered_features.append("dry_fuel_index")

    if "slope_degrees" in df.columns:
        df["slope_factor"] = np.exp(
            np.clip(0.04 * df["slope_degrees"].fillna(0.0), 0.0, 2.0)
        )
        engineered_features.append("slope_factor")

    # 7. Track missing environmental values (do NOT silently invent values)
    missing_counts: dict[str, int] = {}
    present_env_cols = [c for c in EXPECTED_ENV_COLUMNS if c in df.columns]
    missing_env_cols = [c for c in EXPECTED_ENV_COLUMNS if c not in df.columns]
    for c in present_env_cols:
        n_miss = int(df[c].isna().sum())
        if n_miss > 0:
            missing_counts[c] = n_miss

    if missing_env_cols:
        warnings.append(
            f"Missing expected environmental columns: {missing_env_cols}. "
            "Values will remain None rather than being fabricated."
        )

    # 8. Coordinate & 64x64 grid validation
    grid_validation: Optional[dict[str, Any]] = None
    if {"row", "col", "x_m", "y_m"}.issubset(df.columns):
        grid_validation = validate_grid(df, expected_resolution_m=float(CELL_SIZE_METERS))
    elif {"row", "col"}.issubset(df.columns):
        temp_df = df.copy()
        temp_df["x_m"] = temp_df["col"].astype(float) * CELL_SIZE_METERS
        temp_df["y_m"] = temp_df["row"].astype(float) * CELL_SIZE_METERS
        grid_validation = validate_grid(temp_df, expected_resolution_m=float(CELL_SIZE_METERS))
        warnings.append(
            "Dataset lacked explicit x_m/y_m columns; validated local linear indices only "
            "(no CRS or geographic origin assumed)."
        )
    else:
        warnings.append(
            "Dataset lacks (row, col) grid indices; spatial mapping requires explicit "
            "coordinate assignment."
        )

    report = {
        "file_name": path.name,
        "file_format": ext.lstrip("."),
        "data_source": "external_dataset",
        "is_demo": False,
        "crs": crs,
        "origin": origin,
        "crs_note": (
            f"Provided CRS: {crs}"
            if crs
            else "CRS not specified in dataset — pending organiser confirmation."
        ),
        "initial_row_count": initial_rows,
        "final_row_count": int(len(df)),
        "exact_duplicates_removed": exact_dups,
        "coordinate_duplicates_removed": subset_dups,
        "columns_renamed": renamed,
        "present_environmental_columns": present_env_cols,
        "missing_environmental_columns": missing_env_cols,
        "missing_value_counts": missing_counts,
        "missing_values_filled": missing_filled,
        "temporal_columns": temporal_columns,
        "unit_conversions": unit_conversions,
        "engineered_features": engineered_features,
        "grid_validation": grid_validation["data"] if grid_validation and grid_validation.get("ok") else grid_validation,
        "warnings": warnings,
        "processed_at": _utc_now(),
    }

    return {
        "ok": True,
        "dataframe": df,
        "report": report,
    }


def apply_dataframe_to_environment(
    df: pd.DataFrame,
    grid_manager: GridManager,
    env_manager: EnvironmentManager,
    *,
    non_fuel_col: Optional[str] = "is_non_fuel",
) -> dict[str, Any]:
    """
    Map a preprocessed DataFrame with (row, col) columns onto the 64x64 grid
    and environment managers. Skips out-of-bounds rows and records counts.
    """
    if not {"row", "col"}.issubset(df.columns):
        raise ValueError("DataFrame must contain 'row' and 'col' columns")

    grid_manager.initialize_grid("unburned")
    applied = 0
    skipped = 0
    non_fuel_marked = 0

    for record in df.to_dict(orient="records"):
        r_raw = _safe_float(record.get("row"))
        c_raw = _safe_float(record.get("col"))
        if r_raw is None or c_raw is None or r_raw % 1 != 0 or c_raw % 1 != 0:
            skipped += 1
            continue
        r, c = int(r_raw), int(c_raw)
        if not grid_manager.is_valid_coordinate(r, c):
            skipped += 1
            continue

        env_manager.update_cell(
            r,
            c,
            elevation_m=_safe_float(record.get("elevation_m")),
            slope_degrees=_safe_float(record.get("slope_degrees")),
            vegetation_density=_safe_float(record.get("vegetation_density")),
            moisture=_safe_float(record.get("moisture")),
            wind_speed=_safe_float(record.get("wind_speed")),
            wind_direction_degrees=_safe_float(record.get("wind_direction_degrees")),
        )

        if non_fuel_col and non_fuel_col in record:
            val = record[non_fuel_col]
            if val in (True, 1, "1", "true", "True", "yes"):
                grid_manager.update_cell(r, c, "non_fuel")
                non_fuel_marked += 1

        applied += 1

    return {
        "cells_applied": applied,
        "cells_skipped": skipped,
        "non_fuel_cells_marked": non_fuel_marked,
    }


@dataclass
class DemoZone:
    region_id: str
    name: str
    category: str  # forest, habitat, residential_demo, infrastructure_demo, road_corridor_demo
    row_start: int
    row_end: int
    col_start: int
    col_end: int
    priority_weight: float
    is_demo_metadata: bool = True
    notes: str = "Synthetic demonstration zone — NOT verified GIS/demographic data."
    metadata: dict[str, Any] = field(default_factory=dict)


def get_default_demo_zones() -> list[dict[str, Any]]:
    """
    Clearly labelled synthetic zones for demonstrating regional impact
    assessment and priority allocation when organiser GIS layers are absent.
    Does NOT fabricate real-world population counts or casualty estimates.
    """
    return [
        {
            "region_id": "ZONE-N-RIDGE",
            "name": "North Ridge Forest Block (Demo)",
            "category": "forest",
            "row_start": 4,
            "row_end": 22,
            "col_start": 10,
            "col_end": 34,
            "priority_weight": 0.72,
            "is_demo_metadata": True,
            "notes": "Synthetic demonstration forest zone — not verified GIS data.",
        },
        {
            "region_id": "ZONE-C-VALLEY",
            "name": "Central Valley Fuel Corridor (Demo)",
            "category": "habitat",
            "row_start": 20,
            "row_end": 42,
            "col_start": 22,
            "col_end": 46,
            "priority_weight": 0.80,
            "is_demo_metadata": True,
            "notes": "Synthetic demonstration habitat corridor — not verified GIS data.",
        },
        {
            "region_id": "ZONE-E-SETTLEMENT",
            "name": "East Slope Settlement Buffer (Demo)",
            "category": "residential_demo",
            "row_start": 24,
            "row_end": 36,
            "col_start": 46,
            "col_end": 58,
            "priority_weight": 0.95,
            "is_demo_metadata": True,
            "notes": (
                "Synthetic demonstration residential zone label only. "
                "Population count is unavailable (not fabricated)."
            ),
        },
        {
            "region_id": "ZONE-SW-RELAY",
            "name": "Southwest Relay & Utility Sector (Demo)",
            "category": "infrastructure_demo",
            "row_start": 44,
            "row_end": 54,
            "col_start": 14,
            "col_end": 26,
            "priority_weight": 0.88,
            "is_demo_metadata": True,
            "notes": (
                "Synthetic demonstration infrastructure label only. "
                "Asset criticality & service capacity pending verified GIS data."
            ),
        },
    ]


def build_demo_environment(
    grid_manager: GridManager,
    env_manager: EnvironmentManager,
    *,
    scenario_name: str = "demo_nilgiris_ridge",
    wind_speed: float = 9.5,
    wind_direction_degrees: float = 80.0,
    moisture_base: float = 0.24,
    vegetation_base: float = 0.78,
    include_firebreaks: bool = True,
) -> dict[str, Any]:
    """
    Populate a 64x64 grid and environment with a clearly labelled deterministic
    synthetic demonstration terrain (ridge + valley + river/road non-fuel breaks).

    Never presented as real-world verified GIS measurements.
    """
    grid_manager.initialize_grid("unburned")
    rows, cols = grid_manager.rows, grid_manager.cols

    # First pass: synthetic elevation surface (deterministic math functions)
    elev = np.zeros((rows, cols), dtype=np.float64)
    for r in range(rows):
        for c in range(cols):
            # Broad ridge sloping upward toward the east-northeast + minor undulations
            ridge = 1800.0 + 3.8 * c - 1.6 * r
            knoll1 = 180.0 * math.exp(-((r - 22.0) ** 2 + (c - 44.0) ** 2) / 140.0)
            knoll2 = 120.0 * math.exp(-((r - 48.0) ** 2 + (c - 20.0) ** 2) / 110.0)
            valley = -95.0 * math.exp(-((r - 34.0) ** 2 + (c - 28.0) ** 2) / 90.0)
            elev[r, c] = round(ridge + knoll1 + knoll2 + valley, 2)

    # Compute slope in degrees from central finite differences over 100m cell spacing
    gy, gx = np.gradient(elev, float(CELL_SIZE_METERS))
    slope_deg = np.clip(np.degrees(np.arctan(np.hypot(gx, gy))), 0.0, 89.9)

    non_fuel_count = 0
    for r in range(rows):
        for c in range(cols):
            # Deterministic vegetation & moisture variations
            veg_var = 0.14 * math.sin(r / 6.0) * math.cos(c / 7.5)
            veg = _clamp(vegetation_base + veg_var, 0.25, 0.98)

            moist_var = 0.09 * math.cos((r - c) / 9.0)
            moist = _clamp(moisture_base + moist_var, 0.06, 0.85)

            # Slight terrain-correlated wind shift
            local_wind = _clamp(wind_speed + 1.8 * math.sin(r / 12.0), 0.0, 40.0)
            local_dir = (wind_direction_degrees + 6.0 * math.cos(c / 14.0)) % 360.0

            is_non_fuel = False
            if include_firebreaks:
                # River band running roughly north-south near col 42 with a gap
                river_col = int(round(41 + 1.5 * math.sin(r / 8.0)))
                if c == river_col and 8 <= r <= 52 and not (26 <= r <= 31):
                    is_non_fuel = True
                # Rocky ridge / road strip near row 14
                if r == 14 and 38 <= c <= 56:
                    is_non_fuel = True

            if is_non_fuel:
                grid_manager.update_cell(r, c, "non_fuel")
                veg = 0.0
                moist = 1.0
                non_fuel_count += 1

            env_manager.update_cell(
                r,
                c,
                elevation_m=round(float(elev[r, c]), 2),
                slope_degrees=round(float(slope_deg[r, c]), 2),
                vegetation_density=round(float(veg), 3),
                moisture=round(float(moist), 3),
                wind_speed=round(float(local_wind), 2),
                wind_direction_degrees=round(float(local_dir), 1),
            )

    # Apply scenario overrides for specific test scenarios (SC-01..SC-07)
    if scenario_name == "calm_baseline":
        for r in range(rows):
            for c in range(cols):
                env_manager.update_cell(r, c, wind_speed=0.0, moisture=0.5, vegetation_density=0.7)
    elif scenario_name == "high_wind_east":
        for r in range(rows):
            for c in range(cols):
                env_manager.update_cell(r, c, wind_speed=18.0, wind_direction_degrees=90.0)
    elif scenario_name == "low_moisture_drought":
        for r in range(rows):
            for c in range(cols):
                env_manager.update_cell(r, c, moisture=0.08, vegetation_density=0.88)

    return {
        "scenario_name": scenario_name,
        "data_source": "synthetic_demo",
        "is_demo": True,
        "crs": None,
        "origin": None,
        "geography_note": (
            "Synthetic demonstration terrain (64x64, 100m/cell) generated for "
            "offline testing and hackathon demonstration. NOT verified real-world GIS data."
        ),
        "grid_size": GRID_SIZE,
        "cell_size_meters": CELL_SIZE_METERS,
        "non_fuel_cells": non_fuel_count,
        "wind_speed_ms": wind_speed,
        "wind_direction_degrees": wind_direction_degrees,
        "wind_convention": (
            "Bearing wind blows TOWARD (clockwise from North: 0=N, 90=E, 180=S, 270=W)."
        ),
        "moisture_base": moisture_base,
        "vegetation_base": vegetation_base,
        "zones": get_default_demo_zones(),
    }
