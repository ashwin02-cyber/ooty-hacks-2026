"""Unit tests for Fireline input validation."""

import math
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVICE_DIR = PROJECT_ROOT / "ai-service"

if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from preprocessing.fire_preprocessing import (
    FireInputValidationError,
    validate_fire_features,
)


def test_valid_numeric_features():
    features = {"temperature": 31.5, "humidity": 60}
    assert validate_fire_features(features) == features


def test_valid_categorical_features():
    features = {"vegetation": "forest", "wind_direction": "north"}
    assert validate_fire_features(features) == features


def test_valid_boolean_feature():
    features = {"is_dry": True}
    assert validate_fire_features(features) == features


def test_empty_features_are_rejected():
    with pytest.raises(FireInputValidationError):
        validate_fire_features({})


def test_none_value_is_rejected():
    with pytest.raises(FireInputValidationError):
        validate_fire_features({"temperature": None})


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_non_finite_numeric_values_are_rejected(value):
    with pytest.raises(FireInputValidationError):
        validate_fire_features({"temperature": value})


def test_empty_feature_name_is_rejected():
    with pytest.raises(FireInputValidationError):
        validate_fire_features({"": 25})


def test_non_dictionary_input_is_rejected():
    with pytest.raises(FireInputValidationError):
        validate_fire_features(["temperature", 25])


def test_original_input_is_not_modified():
    features = {"temperature": 31.5}
    original = features.copy()

    validate_fire_features(features)

    assert features == original
