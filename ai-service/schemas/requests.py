"""
Mission-agnostic request schemas.
Avoids inventing final mission-specific target variables or dataset schemas.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class FirePredictRequest(BaseModel):
    """Generic tabular/environmental feature payload for future Mission 1 prediction."""

    features: dict[str, Any] = Field(
        ...,
        min_length=1,
        description="Key-value feature map matching the finalized Mission 1 model schema.",
    )
    metadata: dict[str, Any] | None = Field(
        default=None,
        description="Optional request context (timestamp, region_id, sensor_id).",
    )
