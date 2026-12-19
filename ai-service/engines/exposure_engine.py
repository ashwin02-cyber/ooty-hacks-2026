"""
Mission 01 (The Fireline) — Rule-Based Firefighter Exposure Assessment Engine.

Computes deterministic, transparent heuristic exposure indicators for a
firefighter's grid position relative to active fire cells, optional predicted
threat zones, and optional wind conditions. Never makes dispatch decisions and
never fabricates missing spread or wind data.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from schemas.fire_assessment import (
    ExposureSeverity,
    FirefighterExposureRequest,
    FirefighterExposureResult,
)
from simulation.wildfire import CELL_RESOLUTION_M, CellState


@dataclass(frozen=True)
class ExposureThresholds:
    """Configurable rule-based thresholds for firefighter exposure classification."""

    critical_distance_m: float = 100.0
    high_distance_m: float = 300.0
    moderate_distance_m: float = 600.0
    downwind_alignment_threshold: float = 0.5
    moderate_wind_speed_mps: float = 4.0
    high_wind_speed_mps: float = 8.0


_PRECAUTIONS: dict[ExposureSeverity, str] = {
    ExposureSeverity.CRITICAL: (
        "Immediate withdrawal from active or imminent fire zone advised; "
        "verify primary and secondary escape routes."
    ),
    ExposureSeverity.HIGH: (
        "High exposure indicators detected; maintain defensive buffer, "
        "monitor wind shifts and predicted spread closely."
    ),
    ExposureSeverity.MODERATE: (
        "Moderate exposure indicators; maintain situational awareness and "
        "confirm safety zone access."
    ),
    ExposureSeverity.LOW: (
        "Low current exposure indicators; continue routine perimeter monitoring."
    ),
}

_CELL_STATE_NAMES: dict[int, str] = {
    int(CellState.UNBURNED): "UNBURNED",
    int(CellState.BURNING): "BURNING",
    int(CellState.BURNED): "BURNED",
}


class FirefighterExposureEngine:
    """Deterministic rule-based firefighter exposure assessment engine."""

    def __init__(self, thresholds: ExposureThresholds | None = None) -> None:
        self.thresholds = thresholds or ExposureThresholds()

    @staticmethod
    def _wind_vector(wind_direction_deg: float) -> tuple[float, float]:
        """Convert meteorological 'from' bearing to unit vector wind blows TOWARD."""
        rad = math.radians(wind_direction_deg)
        return (math.cos(rad), -math.sin(rad))

    def assess(self, request: FirefighterExposureRequest) -> FirefighterExposureResult:
        """Assess firefighter exposure from current fire grid and optional context."""
        grid = np.asarray(request.fire_grid, dtype=np.int8)
        ff_r, ff_c = request.firefighter_row, request.firefighter_col
        cell_val = int(grid[ff_r, ff_c])
        cell_state_name = _CELL_STATE_NAMES[cell_val]
        in_active_fire = cell_val == int(CellState.BURNING)
        in_burned_cell = cell_val == int(CellState.BURNED)

        # Nearest active fire perimeter (BURNING cells)
        burning_coords = np.argwhere(grid == int(CellState.BURNING))
        nearest_dist_m: float | None = None
        nearest_cell: tuple[int, int] | None = None

        if len(burning_coords) > 0:
            deltas = burning_coords - np.array([ff_r, ff_c])
            dists_m = np.hypot(deltas[:, 0], deltas[:, 1]) * CELL_RESOLUTION_M
            min_idx = int(np.argmin(dists_m))
            nearest_dist_m = round(float(dists_m[min_idx]), 3)
            nearest_cell = (
                int(burning_coords[min_idx, 0]),
                int(burning_coords[min_idx, 1]),
            )

        # Predicted threat zone handling: None = MISSING, [] = EMPTY, non-empty = AVAILABLE
        if request.predicted_threatened_cells is None:
            predicted_status = "MISSING"
            intersects_threat: bool | None = None
        elif len(request.predicted_threatened_cells) == 0:
            predicted_status = "EMPTY"
            intersects_threat = False
        else:
            predicted_status = "AVAILABLE"
            threat_set = set(request.predicted_threatened_cells)
            intersects_threat = (ff_r, ff_c) in threat_set

        # Wind alignment from nearest active fire cell toward firefighter
        wind_speed_mps: float | None = None
        wind_direction_deg: float | None = None
        wind_alignment: float | None = None
        is_downwind: bool | None = None

        if request.wind is not None:
            wind_speed_mps = request.wind.wind_speed_mps
            wind_direction_deg = request.wind.wind_direction_deg
            if nearest_cell is not None and not in_active_fire:
                dr = ff_r - nearest_cell[0]
                dc = ff_c - nearest_cell[1]
                norm = math.hypot(dr, dc)
                if norm > 0.0:
                    u_fire_to_ff = (dr / norm, dc / norm)
                    u_wind = self._wind_vector(wind_direction_deg)
                    wind_alignment = round(
                        u_fire_to_ff[0] * u_wind[0] + u_fire_to_ff[1] * u_wind[1], 4
                    )
                    is_downwind = bool(
                        wind_alignment >= self.thresholds.downwind_alignment_threshold
                        and wind_speed_mps > 0.0
                    )
            elif in_active_fire:
                wind_alignment = 1.0
                is_downwind = wind_speed_mps > 0.0

        # Multi-factor rule-based severity classification & heuristic score
        severity, heuristic_score, reason_codes = self._classify(
            in_active_fire=in_active_fire,
            in_burned_cell=in_burned_cell,
            nearest_dist_m=nearest_dist_m,
            intersects_threat=intersects_threat,
            predicted_status=predicted_status,
            wind_speed_mps=wind_speed_mps,
            is_downwind=is_downwind,
        )

        # Completeness and limitations
        missing_data: list[str] = []
        limitations: list[str] = [
            "heuristic_score is a rule-based indicator, not a calibrated or trained-model probability.",
            "Underlying wildfire simulation is a simplified cellular automaton and is not scientifically validated.",
        ]

        if predicted_status == "MISSING":
            missing_data.append("predicted_threatened_cells")
            limitations.append(
                "Predicted fire spread cells were not provided; threat intersection could not be evaluated."
            )
        if request.wind is None:
            missing_data.append("wind")
            limitations.append(
                "Environmental wind data was not provided; downwind exposure could not be evaluated."
            )
        if request.station_id is None:
            missing_data.append("station_id")

        completeness = "COMPLETE" if not missing_data else "PARTIAL"

        return FirefighterExposureResult(
            incident_id=request.incident_id,
            simulation_step=request.simulation_step,
            firefighter_id=request.firefighter_id,
            station_id=request.station_id,
            firefighter_row=ff_r,
            firefighter_col=ff_c,
            firefighter_cell_state=cell_state_name,
            in_active_fire=in_active_fire,
            in_burned_cell=in_burned_cell,
            nearest_active_fire_distance_m=nearest_dist_m,
            nearest_active_fire_cell=nearest_cell,
            predicted_threat_status=predicted_status,
            intersects_predicted_threat=intersects_threat,
            wind_speed_mps=wind_speed_mps,
            wind_direction_deg=wind_direction_deg,
            wind_alignment=wind_alignment,
            is_downwind_of_fire=is_downwind,
            exposure_severity=severity,
            heuristic_score=round(heuristic_score, 4),
            reason_codes=reason_codes,
            recommended_precaution=_PRECAUTIONS[severity],
            assessment_completeness=completeness,
            missing_data=missing_data,
            limitations=limitations,
        )

    def _classify(
        self,
        *,
        in_active_fire: bool,
        in_burned_cell: bool,
        nearest_dist_m: float | None,
        intersects_threat: bool | None,
        predicted_status: str,
        wind_speed_mps: float | None,
        is_downwind: bool | None,
    ) -> tuple[ExposureSeverity, float, list[str]]:
        t = self.thresholds
        reasons: list[str] = []

        if predicted_status == "MISSING":
            reasons.append("PREDICTED_SPREAD_UNAVAILABLE")
        elif predicted_status == "EMPTY":
            reasons.append("PREDICTED_THREAT_ZONE_EMPTY")

        if wind_speed_mps is None:
            reasons.append("WIND_DATA_UNAVAILABLE")

        if in_active_fire:
            reasons.append("FIREFIGHTER_IN_ACTIVE_FIRE")
            if intersects_threat:
                reasons.append("INTERSECTS_PREDICTED_THREAT")
            return ExposureSeverity.CRITICAL, 1.0, reasons

        if nearest_dist_m is None:
            reasons.append("NO_ACTIVE_FIRE_ON_GRID")
            if intersects_threat:
                reasons.append("INTERSECTS_PREDICTED_THREAT")
                return ExposureSeverity.HIGH, 0.70, reasons
            if in_burned_cell:
                reasons.append("FIREFIGHTER_IN_BURNED_CELL")
                return ExposureSeverity.MODERATE, 0.40, reasons
            reasons.append("LOW_EXPOSURE_INDICATORS")
            return ExposureSeverity.LOW, 0.05, reasons

        # Multi-factor heuristic score (distance + threat intersection + wind + cell state)
        score = 0.0
        if nearest_dist_m <= t.critical_distance_m:
            score += 0.65
            reasons.append("WITHIN_CRITICAL_PERIMETER")
        elif nearest_dist_m <= t.high_distance_m:
            score += 0.45
            reasons.append("WITHIN_HIGH_PERIMETER")
        elif nearest_dist_m <= t.moderate_distance_m:
            score += 0.25
            reasons.append("WITHIN_MODERATE_PERIMETER")
        else:
            score += 0.05

        if intersects_threat:
            score += 0.30
            reasons.append("INTERSECTS_PREDICTED_THREAT")

        strong_wind = wind_speed_mps is not None and wind_speed_mps >= t.high_wind_speed_mps
        mod_wind = wind_speed_mps is not None and wind_speed_mps >= t.moderate_wind_speed_mps

        if is_downwind:
            reasons.append("DOWNWIND_OF_ACTIVE_FIRE")
            score += 0.20 if strong_wind else 0.12
        if strong_wind:
            reasons.append("HIGH_WIND_EXPOSURE")

        if in_burned_cell:
            score += 0.10
            reasons.append("FIREFIGHTER_IN_BURNED_CELL")

        score = min(1.0, max(0.0, score))

        # Rule-based severity combining multiple factors (never straight-line distance alone)
        if nearest_dist_m <= t.critical_distance_m or (
            intersects_threat and (nearest_dist_m <= t.high_distance_m or bool(is_downwind and strong_wind))
        ):
            severity = ExposureSeverity.CRITICAL
        elif (
            intersects_threat
            or nearest_dist_m <= t.high_distance_m
            or (nearest_dist_m <= t.moderate_distance_m and bool(is_downwind and mod_wind))
        ):
            severity = ExposureSeverity.HIGH
        elif (
            nearest_dist_m <= t.moderate_distance_m
            or in_burned_cell
            or bool(is_downwind and strong_wind)
        ):
            severity = ExposureSeverity.MODERATE
        else:
            severity = ExposureSeverity.LOW
            reasons.append("LOW_EXPOSURE_INDICATORS")

        return severity, score, reasons
