"""Data validation and fire-engine readiness tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVICE_DIR = PROJECT_ROOT / "ai-service"
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from engines.fire_engine import FireEngine, FireModelNotReadyError  # noqa: E402


def test_fire_engine_does_not_fabricate_predictions() -> None:
    engine = FireEngine(model_path=PROJECT_ROOT / "models" / "fire" / "missing_fire_model.joblib")
    assert engine.is_ready() is False
    with pytest.raises(FireModelNotReadyError):
        engine.ensure_ready()


def test_expected_project_directories_exist() -> None:
    for rel in (
        "ai-service",
        "models/vision",
        "models/audio",
        "models/fire",
        "models/hf_cache",
        "datasets/fire",
        "datasets/wildlife_images",
        "datasets/wildlife_audio",
        "datasets/metadata",
        "logs",
        "scripts",
        "tests",
    ):
        assert (PROJECT_ROOT / rel).exists(), f"Expected directory missing: {rel}"
