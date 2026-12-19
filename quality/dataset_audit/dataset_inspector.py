"""
Dataset-independent audit tool for The Fireline.
Reports file metadata, shape, dtypes, missing/duplicate counts,
numeric summaries (min/max/mean/std), and invalid/unexpected values.
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SUPPORTED_EXTENSIONS = {".csv", ".tsv", ".json", ".jsonl", ".parquet", ".xlsx"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _to_native(value: Any) -> Any:
    """Cast numpy/pandas scalars to native Python types for safe JSON serialization."""
    if value is None or (isinstance(value, float) and (math.isnan(value) or math.isinf(value))):
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        val = float(value)
        return None if (math.isnan(val) or math.isinf(val)) else val
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def _load_dataframe(file_path: Path) -> pd.DataFrame:
    ext = file_path.suffix.lower()
    if ext == ".csv":
        return pd.read_csv(file_path, keep_default_na=False, na_values=[""])
    if ext == ".tsv":
        return pd.read_csv(file_path, sep="\t")
    if ext == ".json":
        return pd.read_json(file_path)
    if ext == ".jsonl":
        return pd.read_json(file_path, lines=True)
    if ext == ".parquet":
        return pd.read_parquet(file_path)
    if ext == ".xlsx":
        return pd.read_excel(file_path)
    raise ValueError(f"Unsupported file format: {ext}")


def _detect_invalid_values(series: pd.Series) -> dict[str, Any]:
    """Flag NaN/null, infinities, empty/whitespace strings, and suspicious placeholder strings."""
    flags: dict[str, Any] = {}
    if pd.api.types.is_numeric_dtype(series):
        inf_count = int(np.isinf(series.to_numpy(dtype="float64", na_value=np.nan)).sum())
        if inf_count > 0:
            flags["infinite_count"] = inf_count
    elif pd.api.types.is_string_dtype(series) or series.dtype == "object":
        non_null = series.dropna().astype(str)
        empty_count = int((non_null.str.strip() == "").sum())
        sentinel_tokens = {"nan", "null", "none", "n/a", "na", "inf", "-inf", "?"}
        sentinel_count = int(non_null.str.strip().str.lower().isin(sentinel_tokens).sum())
        if empty_count > 0:
            flags["empty_or_whitespace_count"] = empty_count
        if sentinel_count > 0:
            flags["sentinel_string_count"] = sentinel_count
    return flags


def inspect_dataset(file_path: str | Path) -> dict[str, Any]:
    """Inspect a single dataset file and return a contract-compliant JSON envelope."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return {
            "ok": False,
            "error": f"File not found: {path}",
            "code": "FILE_NOT_FOUND",
        }

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return {
            "ok": False,
            "error": f"Unsupported extension '{ext}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}",
            "code": "UNSUPPORTED_FORMAT",
        }

    try:
        df = _load_dataframe(path)
    except Exception as exc:
        return {
            "ok": False,
            "error": f"Failed to read {path.name}: {exc}",
            "code": "DATASET_READ_ERROR",
        }

    row_count, col_count = int(df.shape[0]), int(df.shape[1])
    duplicate_rows = int(df.duplicated().sum()) if row_count > 0 else 0

    columns_report: list[dict[str, Any]] = []
    for col in df.columns:
        series = df[col]
        missing_count = int(series.isna().sum())
        missing_ratio = float(missing_count / row_count) if row_count > 0 else 0.0

        col_info: dict[str, Any] = {
            "name": str(col),
            "dtype": str(series.dtype),
            "missing_count": missing_count,
            "missing_ratio": round(missing_ratio, 4),
            "unique_count": int(series.nunique(dropna=True)),
            "duplicate_count": int(row_count - missing_count - series.nunique(dropna=True)),
            "invalid_flags": _detect_invalid_values(series),
        }

        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            clean = series.replace([np.inf, -np.inf], np.nan).dropna()
            if len(clean) > 0:
                col_info["stats"] = {
                    "min": _to_native(clean.min()),
                    "max": _to_native(clean.max()),
                    "mean": _to_native(round(float(clean.mean()), 6)),
                    "std": _to_native(round(float(clean.std(ddof=1)), 6)) if len(clean) > 1 else 0.0,
                }
            else:
                col_info["stats"] = {"min": None, "max": None, "mean": None, "std": None}

        columns_report.append(col_info)

    return {
        "ok": True,
        "data": {
            "file_name": path.name,
            "file_format": ext.lstrip("."),
            "file_size_bytes": int(path.stat().st_size),
            "row_count": row_count,
            "column_count": col_count,
            "duplicate_row_count": duplicate_rows,
            "columns": columns_report,
        },
        "meta": {"timestamp": _utc_now(), "inference_ms": 0},
    }


def inspect_directory(directory: str | Path) -> dict[str, Any]:
    """Audit all supported dataset files in a directory."""
    root = Path(directory)
    if not root.exists() or not root.is_dir():
        return {
            "ok": False,
            "error": f"Directory not found: {root}",
            "code": "DIR_NOT_FOUND",
        }

    files = sorted(
        p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    reports = [inspect_dataset(f) for f in files]
    return {
        "ok": True,
        "data": {
            "directory": str(root),
            "total_files": len(reports),
            "reports": reports,
        },
        "meta": {"timestamp": _utc_now(), "inference_ms": 0},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect dataset files for The Fireline QA.")
    parser.add_argument("target", help="Path to a dataset file or directory.")
    parser.add_argument("--output", "-o", help="Optional path to write JSON report.")
    args = parser.parse_args()

    target = Path(args.target)
    result = inspect_directory(target) if target.is_dir() else inspect_dataset(target)
    payload = json.dumps(result, indent=2)

    if args.output:
        Path(args.output).write_text(payload, encoding="utf-8")
    else:
        print(payload)


if __name__ == "__main__":
    main()
