"""
Pydantic request and response schemas for Mission 01 (The Fireline)
Firefighter Exposure Assessment and Regional Impact Assessment endpoints.
"""

from __future__ import annotations

import math
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator

from simulation.wildfire import GRID_SIZE, CellState

_VALID_CELL_STATES = {int(CellState.UNBURNED), int(CellState.BURNING), int(CellState.BURNED)}


def _validate_grid_64x64(grid: list[list[int]]) -> list[list[int]]:
    if len(grid) != GRID_SIZE:
        raise ValueError(f"fire_grid must have {GRID_SIZE} rows, got {len(grid)}.")
    for r_idx, row in enumerate(grid):
        if len(row) != GRID_SIZE:
            raise ValueError(
                f"fire_grid row {r_idx} must have {GRID_SIZE} columns, got {len(row)}."
            )
        for c_idx, val in enumerate(row):
            if isinstance(val, bool) or val not in _VALID_CELL_STATES:
                raise ValueError(
                    f"fire_grid[{r_idx}][{c_idx}]={val!r} must be 0 (UNBURNED), 1 (BURNING), or 2 (BURNED)."
                )
    return grid


def _validate_cell_coords(cells: list[tuple[int, int]] | None) -> list[tuple[int, int]] | None:
    if cells is None:
        return None
    validated: list[tuple[int, int]] = []
    for idx, cell in enumerate(cells):
        if len(cell) != 2:
            raise ValueError(f"Cell at index {idx} must be a (row, col) pair.")
        r, c = cell
        if isinstance(r, bool) or isinstance(c, bool):
            raise ValueError(f"Cell at index {idx} coordinates must be integers.")
        if not (0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE):
            raise ValueError(
                f"Cell ({r}, {c}) at index {idx} is outside the {GRID_SIZE}x{GRID_SIZE} grid."
            )
        validated.append((int(r), int(c)))
    return validated


class ExposureSeverity(str, Enum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class RegionType(str, Enum):
    RESIDENTIAL = "RESIDENTIAL"
    ENVIRONMENTAL = "ENVIRONMENTAL"
    INFRASTRUCTURE = "INFRASTRUCTURE"
    OTHER = "OTHER"


class RegionalExposureClass(str, Enum):
    NONE = "NONE"
    THREATENED = "THREATENED"
    PARTIALLY_AFFECTED = "PARTIALLY_AFFECTED"
    EXTENSIVELY_AFFECTED = "EXTENSIVELY_AFFECTED"
    INDETERMINATE = "INDETERMINATE"


class WindInfo(BaseModel):
    """Environmental wind information."""

    wind_speed_mps: float = Field(..., ge=0.0, description="Wind speed in metres per second.")
    wind_direction_deg: float = Field(
        ...,
        ge=0.0,
        lt=360.0,
        description="Meteorological bearing (degrees) wind blows FROM (0=N, 90=E, 180=S, 270=W).",
    )

    @field_validator("wind_speed_mps", "wind_direction_deg")
    @classmethod
    def _must_be_finite(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Wind values must be finite numbers.")
        return float(v)


class FirefighterExposureRequest(BaseModel):
    """Request payload for Firefighter Exposure Assessment."""

    incident_id: str = Field(..., min_length=1)
    simulation_step: int = Field(..., ge=0)
    fire_grid: list[list[int]] = Field(
        ...,
        description="Current 64x64 fire grid (0=UNBURNED, 1=BURNING, 2=BURNED).",
    )
    predicted_threatened_cells: list[tuple[int, int]] | None = Field(
        default=None,
        description="Optional predicted threatened (row, col) cells. None = missing prediction; [] = empty threat zone.",
    )
    firefighter_id: str = Field(..., min_length=1)
    station_id: str | None = Field(default=None, min_length=1)
    firefighter_row: int = Field(..., ge=0, lt=GRID_SIZE)
    firefighter_col: int = Field(..., ge=0, lt=GRID_SIZE)
    wind: WindInfo | None = None

    @field_validator("fire_grid")
    @classmethod
    def _check_grid(cls, v: list[list[int]]) -> list[list[int]]:
        return _validate_grid_64x64(v)

    @field_validator("predicted_threatened_cells")
    @classmethod
    def _check_predicted_cells(
        cls, v: list[tuple[int, int]] | None
    ) -> list[tuple[int, int]] | None:
        return _validate_cell_coords(v)


class FirefighterExposureResult(BaseModel):
    """Structured output for Firefighter Exposure Assessment."""

    incident_id: str
    simulation_step: int
    firefighter_id: str
    station_id: str | None
    firefighter_row: int
    firefighter_col: int
    firefighter_cell_state: str
    in_active_fire: bool
    in_burned_cell: bool
    nearest_active_fire_distance_m: float | None
    nearest_active_fire_cell: tuple[int, int] | None
    predicted_threat_status: str
    intersects_predicted_threat: bool | None
    wind_speed_mps: float | None
    wind_direction_deg: float | None
    wind_alignment: float | None
    is_downwind_of_fire: bool | None
    exposure_severity: ExposureSeverity
    heuristic_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Rule-based heuristic exposure score in [0, 1]; NOT a trained-model probability.",
    )
    score_type: str = "HEURISTIC_RULE_BASED"
    is_calibrated_probability: bool = False
    reason_codes: list[str]
    recommended_precaution: str
    assessment_completeness: str
    missing_data: list[str]
    limitations: list[str]


class RegionDefinition(BaseModel):
    """Definition of a geographic/asset region on the 64x64 grid."""

    region_id: str = Field(..., min_length=1)
    region_type: RegionType
    cells: list[tuple[int, int]] = Field(..., min_length=1)
    asset_data: dict[str, Any] | None = Field(
        default=None,
        description="Optional asset metadata. If omitted, asset impact is reported as incomplete.",
    )

    @field_validator("cells")
    @classmethod
    def _check_cells(cls, v: list[tuple[int, int]]) -> list[tuple[int, int]]:
        checked = _validate_cell_coords(v)
        assert checked is not None
        return checked


class RegionalEnvironmentInfo(BaseModel):
    """Optional environmental summary for regional impact context."""

    wind: WindInfo | None = None
    mean_fuel_density: float | None = Field(default=None, ge=0.0, le=1.0)
    mean_fuel_moisture: float | None = Field(default=None, ge=0.0, le=1.0)


class RegionalImpactRequest(BaseModel):
    """Request payload for Regional Impact Assessment."""

    incident_id: str = Field(..., min_length=1)
    simulation_step: int = Field(..., ge=0)
    fire_grid: list[list[int]] = Field(
        ...,
        description="Current 64x64 fire grid (0=UNBURNED, 1=BURNING, 2=BURNED).",
    )
    predicted_threatened_cells: list[tuple[int, int]] | None = Field(
        default=None,
        description="Optional predicted threatened (row, col) cells. None = missing prediction; [] = empty threat zone.",
    )
    regions: list[RegionDefinition] | None = Field(
        default=None,
        description="Optional list of region definitions on the 64x64 grid.",
    )
    environment: RegionalEnvironmentInfo | None = None

    @field_validator("fire_grid")
    @classmethod
    def _check_grid(cls, v: list[list[int]]) -> list[list[int]]:
        return _validate_grid_64x64(v)

    @field_validator("predicted_threatened_cells")
    @classmethod
    def _check_predicted_cells(
        cls, v: list[tuple[int, int]] | None
    ) -> list[tuple[int, int]] | None:
        return _validate_cell_coords(v)


class RegionImpactAssessment(BaseModel):
    """Impact and threat evidence for a single region."""

    region_id: str
    region_type: RegionType
    total_cells: int
    already_affected_cells_count: int
    burning_cells_count: int
    burned_cells_count: int
    already_affected_area_ha: float
    currently_threatened_cells_count: int
    currently_threatened_area_ha: float
    unclassified_cells_count: int
    unthreatened_cells_count: int
    exposure_classification: RegionalExposureClass
    asset_assessment_complete: bool
    supporting_evidence: list[str]
    reason_codes: list[str]


class RegionalImpactResult(BaseModel):
    """Structured output for Regional Impact Assessment."""

    incident_id: str
    simulation_step: int
    grid_burning_cells_count: int
    grid_burned_cells_count: int
    grid_affected_area_ha: float
    predicted_threat_status: str
    predicted_threatened_cells_count: int | None
    region_assessments: list[RegionImpactAssessment]
    assessment_completeness: str
    missing_data: list[str]
    limitations: list[str]
