"""Environment, Python 3.12, venv, and required package import tests."""

from __future__ import annotations

import importlib
import importlib.metadata
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)


def test_python_version_and_venv() -> None:
    assert sys.version_info[:2] == (3, 12), f"Expected Python 3.12, got {sys.version}"
    assert sys.prefix != sys.base_prefix, "Tests must run inside the project virtual environment"
    assert Path(sys.prefix).resolve() == (PROJECT_ROOT / ".venv").resolve()


def test_hf_home_points_to_e_drive() -> None:
    hf_home = os.environ.get("HF_HOME", "")
    assert hf_home, "HF_HOME must be configured"
    assert hf_home.upper().startswith("E:"), f"HF_HOME should reside on E:, got {hf_home}"


def test_required_packages_importable() -> None:
    required = [
        ("torch", "torch"),
        ("torchvision", "torchvision"),
        ("torchaudio", "torchaudio"),
        ("ultralytics", "ultralytics"),
        ("opencv-python", "cv2"),
        ("Pillow", "PIL"),
        ("transformers", "transformers"),
        ("accelerate", "accelerate"),
        ("safetensors", "safetensors"),
        ("librosa", "librosa"),
        ("soundfile", "soundfile"),
        ("numpy", "numpy"),
        ("pandas", "pandas"),
        ("scikit-learn", "sklearn"),
        ("xgboost", "xgboost"),
        ("matplotlib", "matplotlib"),
        ("fastapi", "fastapi"),
        ("uvicorn", "uvicorn"),
        ("python-multipart", "python_multipart"),
        ("pydantic", "pydantic"),
        ("requests", "requests"),
        ("httpx", "httpx"),
        ("python-dotenv", "dotenv"),
        ("pytest", "pytest"),
    ]
    for dist_name, mod_name in required:
        ver = importlib.metadata.version(dist_name)
        assert ver, f"Missing distribution {dist_name}"
        mod = importlib.import_module(mod_name)
        assert mod is not None
