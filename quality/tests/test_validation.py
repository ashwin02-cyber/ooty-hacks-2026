"""
Unit & Integration QA tests for The Fireline (quality/ module).
Uses small synthetic fixtures — never assumes organiser dataset values.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quality.dataset_audit.dataset_inspector import inspect_dataset
from quality.grid_validation.grid_validator import validate_grid

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://localhost:8001")


def _make_valid_64x64_grid() -> pd.DataFrame:
    rows, cols = np.meshgrid(np.arange(64), np.arange(64), indexing="ij")
    return pd.DataFrame({
        "row": rows.ravel(),
        "col": cols.ravel(),
        "x_m": (cols.ravel() * 100.0),
        "y_m": (rows.ravel() * 100.0),
    })


# ---------------------------------------------------------------------------
# Task 1: Dataset Inspector Tests
# ---------------------------------------------------------------------------

def test_inspect_dataset_valid_csv(tmp_path: Path) -> None:
    csv_path = tmp_path / "sample.csv"
    df = pd.DataFrame({
        "col_a": [1.0, 2.0, 3.0, 2.0, None],
        "col_b": ["x", "y", " ", "y", "none"],
    })
    df.to_csv(csv_path, index=False)

    res = inspect_dataset(csv_path)
    assert res["ok"] is True
    assert res["data"]["file_name"] == "sample.csv"
    assert res["data"]["file_format"] == "csv"
    assert res["data"]["row_count"] == 5
    assert res["data"]["column_count"] == 2

    col_a = next(c for c in res["data"]["columns"] if c["name"] == "col_a")
    assert col_a["missing_count"] == 1
    assert col_a["stats"]["min"] == 1.0
    assert col_a["stats"]["max"] == 3.0

    col_b = next(c for c in res["data"]["columns"] if c["name"] == "col_b")
    assert col_b["invalid_flags"]["empty_or_whitespace_count"] == 1
    assert col_b["invalid_flags"]["sentinel_string_count"] == 1


def test_inspect_dataset_missing_file() -> None:
    res = inspect_dataset("does_not_exist.csv")
    assert res["ok"] is False
    assert res["code"] == "FILE_NOT_FOUND"


# ---------------------------------------------------------------------------
# Task 2: 64x64 Grid Validator Tests
# ---------------------------------------------------------------------------

def test_grid_validator_accepts_valid_64x64() -> None:
    df = _make_valid_64x64_grid()
    res = validate_grid(df)
    assert res["ok"] is True
    assert res["data"]["is_valid"] is True
    assert res["data"]["cell_count"] == 4096
    assert all(res["data"]["checks"].values())


def test_grid_validator_detects_missing_and_duplicate_cells() -> None:
    df = _make_valid_64x64_grid()
    # Drop cell (0, 0) and duplicate cell (1, 1) to keep row count at 4,096
    df = df.iloc[1:].copy()
    df = pd.concat([df, df.iloc[[64]]], ignore_index=True)

    res = validate_grid(df)
    assert res["ok"] is True
    assert res["data"]["is_valid"] is False
    assert res["data"]["checks"]["no_missing_cells"] is False
    assert res["data"]["checks"]["no_duplicates"] is False


def test_grid_validator_detects_bad_resolution() -> None:
    df = _make_valid_64x64_grid()
    df["x_m"] = df["col"] * 50.0  # Wrong resolution (50m instead of 100m)

    res = validate_grid(df)
    assert res["ok"] is True
    assert res["data"]["is_valid"] is False
    assert res["data"]["checks"]["resolution_valid"] is False


# ---------------------------------------------------------------------------
# Task 5: Integration / Contract Smoke Tests (run once services are live)
# ---------------------------------------------------------------------------

@pytest.mark.integration
def test_health_endpoints() -> None:
    import requests

    for name, url in [("backend", BACKEND_URL), ("ai-service", AI_SERVICE_URL)]:
        resp = requests.get(f"{url}/health", timeout=15)
        assert resp.status_code == 200, f"{name} /health failed"
        body = resp.json()
        assert body.get("status") == "ok"
        assert "service" in body


@pytest.mark.integration
def test_cors_headers_present() -> None:
    import requests

    resp = requests.options(
        f"{BACKEND_URL}/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
        timeout=15,
    )
    assert resp.headers.get("access-control-allow-origin") in ("*", "http://localhost:5173")
