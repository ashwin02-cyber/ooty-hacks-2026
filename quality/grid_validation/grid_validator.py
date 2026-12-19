"""
64x64 spatial grid validator for The Fireline.
Verifies:
- Exactly 4,096 cells
- 100m x 100m cell resolution
- Valid row and column indices (0..63)
- Missing spatial cells
- Duplicate cell coordinates
- Consistent linear coordinate mapping (x = col * 100, y = row * 100)
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd

EXPECTED_ROWS = 64
EXPECTED_COLS = 64
EXPECTED_CELL_COUNT = EXPECTED_ROWS * EXPECTED_COLS  # 4,096
EXPECTED_RESOLUTION_M = 100.0
COORD_TOLERANCE = 1e-6


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_grid(
    df: pd.DataFrame,
    row_col: str = "row",
    col_col: str = "col",
    x_col: str = "x_m",
    y_col: str = "y_m",
    expected_resolution_m: float = EXPECTED_RESOLUTION_M,
    expected_rows: int = EXPECTED_ROWS,
    expected_cols: int = EXPECTED_COLS,
) -> dict[str, Any]:
    """Validate grid integrity and return a contract-compliant JSON envelope."""
    required = [row_col, col_col, x_col, y_col]
    missing_cols = [c for c in required if c not in df.columns]
    if missing_cols:
        return {
            "ok": False,
            "error": f"Missing required grid columns: {missing_cols}",
            "code": "MISSING_GRID_COLUMNS",
        }

    issues: list[dict[str, Any]] = []
    expected_total = expected_rows * expected_cols
    actual_total = int(len(df))

    # 1. Exact cell count check
    cell_count_valid = actual_total == expected_total
    if not cell_count_valid:
        issues.append({
            "check": "cell_count",
            "expected": expected_total,
            "actual": actual_total,
            "message": f"Expected {expected_total} cells, found {actual_total}.",
        })

    # 2. Valid row and column indices
    rows = df[row_col]
    cols = df[col_col]
    invalid_row_mask = rows.isna() | (rows < 0) | (rows >= expected_rows) | (rows % 1 != 0)
    invalid_col_mask = cols.isna() | (cols < 0) | (cols >= expected_cols) | (cols % 1 != 0)
    invalid_index_count = int((invalid_row_mask | invalid_col_mask).sum())
    indices_valid = invalid_index_count == 0
    if not indices_valid:
        issues.append({
            "check": "index_bounds",
            "invalid_count": invalid_index_count,
            "message": f"Found {invalid_index_count} rows with out-of-bounds or non-integer indices.",
        })

    # 3. Missing spatial cells
    valid_pairs = {
        (int(r), int(c))
        for r, c in zip(rows[~invalid_row_mask & ~invalid_col_mask], cols[~invalid_row_mask & ~invalid_col_mask])
    }
    expected_pairs = {(r, c) for r in range(expected_rows) for c in range(expected_cols)}
    missing_cells = sorted(expected_pairs - valid_pairs)
    no_missing_cells = len(missing_cells) == 0
    if not no_missing_cells:
        issues.append({
            "check": "missing_cells",
            "missing_count": len(missing_cells),
            "sample_missing": [[r, c] for r, c in missing_cells[:10]],
            "message": f"Missing {len(missing_cells)} spatial cells out of {expected_total}.",
        })

    # 4. Duplicate cell coordinates (by index pair and by x/y coordinate)
    dup_index_count = int(df.duplicated(subset=[row_col, col_col]).sum())
    dup_coord_count = int(df.duplicated(subset=[x_col, y_col]).sum())
    no_duplicates = (dup_index_count == 0) and (dup_coord_count == 0)
    if not no_duplicates:
        issues.append({
            "check": "duplicate_coordinates",
            "duplicate_index_pairs": dup_index_count,
            "duplicate_xy_pairs": dup_coord_count,
            "message": "Duplicate cell indices or (x, y) coordinates detected.",
        })

    # 5. 100m x 100m resolution check
    unique_x = sorted(df[x_col].dropna().unique().tolist())
    unique_y = sorted(df[y_col].dropna().unique().tolist())
    x_steps = [round(unique_x[i + 1] - unique_x[i], 6) for i in range(len(unique_x) - 1)]
    y_steps = [round(unique_y[i + 1] - unique_y[i], 6) for i in range(len(unique_y) - 1)]
    x_res_ok = bool(x_steps) and all(abs(s - expected_resolution_m) <= COORD_TOLERANCE for s in x_steps)
    y_res_ok = bool(y_steps) and all(abs(s - expected_resolution_m) <= COORD_TOLERANCE for s in y_steps)
    resolution_valid = x_res_ok and y_res_ok
    if not resolution_valid:
        issues.append({
            "check": "cell_resolution",
            "expected_resolution_m": expected_resolution_m,
            "observed_x_steps": sorted(set(x_steps))[:5],
            "observed_y_steps": sorted(set(y_steps))[:5],
            "message": f"Grid spacing is not uniformly {expected_resolution_m}m x {expected_resolution_m}m.",
        })

    # 6. Consistent linear coordinate mapping relative to origin (min x, min y)
    x_origin = float(min(unique_x)) if unique_x else 0.0
    y_origin = float(min(unique_y)) if unique_y else 0.0
    expected_x = x_origin + df[col_col].astype(float) * expected_resolution_m
    expected_y = y_origin + df[row_col].astype(float) * expected_resolution_m
    mapping_mismatch = (
        (df[x_col].astype(float) - expected_x).abs() > COORD_TOLERANCE
    ) | (
        (df[y_col].astype(float) - expected_y).abs() > COORD_TOLERANCE
    )
    mismatch_count = int(mapping_mismatch.fillna(True).sum())
    mapping_valid = mismatch_count == 0
    if not mapping_valid:
        issues.append({
            "check": "coordinate_mapping",
            "mismatch_count": mismatch_count,
            "message": f"Found {mismatch_count} cells violating linear origin + index * {expected_resolution_m}m mapping.",
        })

    is_valid = len(issues) == 0
    return {
        "ok": True,
        "data": {
            "is_valid": is_valid,
            "cell_count": actual_total,
            "expected_cell_count": expected_total,
            "checks": {
                "cell_count_valid": cell_count_valid,
                "indices_valid": indices_valid,
                "no_missing_cells": no_missing_cells,
                "no_duplicates": no_duplicates,
                "resolution_valid": resolution_valid,
                "mapping_valid": mapping_valid,
            },
            "issue_count": len(issues),
            "issues": issues,
        },
        "meta": {"timestamp": _utc_now(), "inference_ms": 0},
    }
