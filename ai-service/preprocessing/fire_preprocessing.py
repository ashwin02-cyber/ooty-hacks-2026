"""Input validation and preprocessing utilities for Fireline predictions."""

from __future__ import annotations

import math
from numbers import Real
from typing import Any


class FireInputValidationError(ValueError):
    """Raised when fire prediction features are invalid."""


def validate_fire_features(features: dict[str, Any]) -> dict[str, Any]:
    """Validate feature names and values without changing the input schema."""

    if not isinstance(features, dict):
        raise FireInputValidationError("Features must be a dictionary.")

    if not features:
        raise FireInputValidationError("At least one feature is required.")

    cleaned: dict[str, Any] = {}

    for name, value in features.items():
        if not isinstance(name, str) or not name.strip():
            raise FireInputValidationError(
                "Feature names must be non-empty strings."
            )

        if value is None:
            raise FireInputValidationError(
                f"Feature '{name}' cannot be missing."
            )

        if isinstance(value, bool):
            cleaned[name] = value
            continue

        if isinstance(value, Real):
            if not math.isfinite(float(value)):
                raise FireInputValidationError(
                    f"Feature '{name}' must be finite."
                )

        cleaned[name] = value

    return cleaned
