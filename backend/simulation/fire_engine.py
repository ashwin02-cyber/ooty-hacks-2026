"""
Physics-informed cellular wildfire propagation engine for The Fireline.

Grid conventions (docs-and-assets/fireline_api_contract.md):
- 64 x 64 cells, 100m x 100m per cell (1.0 hectare per cell)
- 10 minutes per simulation step
- Row 0 = North, rows increase Southward (+dr)
- Col 0 = West, cols increase Eastward (+dc)
- wind_direction_degrees: bearing wind blows TOWARD, clockwise from North
  (0 deg = N, 90 deg = E, 180 deg = S, 270 deg = W).

Compatibility note:
- When constructed as FireEngine(grid_manager) without environment_manager
  and enable_propagation=False (the legacy default), advance_step() preserves
  the original single-step burn transition required by existing unit tests.
- When environment_manager is provided OR enable_propagation=True, full
  physics-informed 8-neighbor fire propagation runs with a double-buffered
  next-state grid, multi-step burn duration, and seeded deterministic RNG.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional

from backend.config.settings import (
    CELL_SIZE_METERS,
    DEFAULT_RANDOM_SEED,
    SIMULATION_INTERVAL_MINUTES,
)
from backend.simulation.environment import EnvironmentalCell, EnvironmentManager
from backend.simulation.grid_manager import GridManager


class FireState(str, Enum):
    UNINITIALIZED = "uninitialized"
    UNBURNED = "unburned"
    BURNING = "burning"
    BURNED = "burned"
    NON_FUEL = "non_fuel"


@dataclass
class SimulationMetrics:
    current_step: int = 0
    total_burning_cells: int = 0
    total_burned_cells: int = 0
    total_burned_area_hectares: float = 0.0
    total_unburned_cells: int = 0
    total_non_fuel_cells: int = 0
    peak_burning_cells: int = 0
    suppressed_cells: int = 0
    containment_time_minutes: Optional[int] = None
    ever_ignited: bool = False


# 8-neighbor offsets: (dr, dc, step_distance_cells)
NEIGHBOR_OFFSETS: tuple[tuple[int, int, float], ...] = (
    (-1, 0, 1.0),
    (1, 0, 1.0),
    (0, -1, 1.0),
    (0, 1, 1.0),
    (-1, -1, math.sqrt(2.0)),
    (-1, 1, math.sqrt(2.0)),
    (1, -1, math.sqrt(2.0)),
    (1, 1, math.sqrt(2.0)),
)


def _clamp(value: float, lo: float, hi: float) -> float:
    if math.isnan(value) or math.isinf(value):
        return lo
    return max(lo, min(hi, value))


def _safe_float(value: Optional[float], default: float) -> float:
    if value is None:
        return default
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(num) or math.isinf(num):
        return default
    return num


class FireEngine:
    """Deterministic cellular wildfire simulation engine."""

    # Model calibration constants (documented simplified Rothermel-inspired model)
    BASE_SPREAD_RATE: float = 0.42
    MOISTURE_DAMPING_K: float = 2.8
    WIND_SPEED_COEFF: float = 0.14
    WIND_MAX_MULTIPLIER: float = 3.2
    WIND_UPWIND_FLOOR: float = 0.25
    SLOPE_COEFF: float = 1.6
    SLOPE_MAX_MULTIPLIER: float = 2.6
    SLOPE_MIN_MULTIPLIER: float = 0.55
    BASE_BURN_DURATION_STEPS: int = 3  # 30 minutes base duration at full fuel

    def __init__(
        self,
        grid_manager: GridManager,
        environment_manager: Optional[EnvironmentManager] = None,
        *,
        enable_propagation: Optional[bool] = None,
        seed: int = DEFAULT_RANDOM_SEED,
        interval_minutes: int = SIMULATION_INTERVAL_MINUTES,
        cell_size_meters: int = CELL_SIZE_METERS,
        burn_duration_steps: int = BASE_BURN_DURATION_STEPS,
    ):
        self.grid_manager = grid_manager
        self.environment_manager = environment_manager
        self.enable_propagation = (
            enable_propagation
            if enable_propagation is not None
            else (environment_manager is not None)
        )
        self.seed = int(seed)
        self._rng = random.Random(self.seed)

        self.interval_minutes = int(interval_minutes)
        self.cell_size_meters = int(cell_size_meters)
        # 100m x 100m = 10,000 m^2 = 1.0 ha
        self.cell_area_hectares = (self.cell_size_meters * self.cell_size_meters) / 10000.0
        self.burn_duration_steps = max(1, int(burn_duration_steps))

        self.metrics = SimulationMetrics()

        # Per-cell remaining burn duration (steps) for active burning cells
        self._burn_timer: list[list[int]] = [
            [0 for _ in range(self.grid_manager.cols)]
            for _ in range(self.grid_manager.rows)
        ]
        # Per-cell suppression resistance (0.0 = unsuppressed, 1.0 = wet/extinguished line)
        self._suppression_level: list[list[float]] = [
            [0.0 for _ in range(self.grid_manager.cols)]
            for _ in range(self.grid_manager.rows)
        ]
        # Cells changed in the most recent step (for contract delta updates)
        self.last_changed_cells: list[dict[str, Any]] = []
        # Initial ignition points recorded for traceability
        self.ignition_points: list[dict[str, int]] = []

        self._update_metrics()

    def _cell_env(self, row: int, col: int) -> EnvironmentalCell:
        if self.environment_manager is None:
            return EnvironmentalCell()
        return self.environment_manager.get_cell(row, col)

    def _compute_cell_burn_duration(self, row: int, col: int) -> int:
        env = self._cell_env(row, col)
        veg = _safe_float(env.vegetation_density, 0.7)
        moist = _safe_float(env.moisture, 0.3)
        # Higher fuel density burns slightly longer; very high moisture shortens duration slightly
        duration = self.burn_duration_steps * (0.65 + 0.7 * _clamp(veg, 0.0, 1.0)) * (
            1.1 - 0.35 * _clamp(moist, 0.0, 1.0)
        )
        return max(1, min(8, int(round(duration))))

    def ignite_cell(self, row: int, col: int) -> None:
        cell = self.grid_manager.get_cell(row, col)

        if cell.state == FireState.NON_FUEL.value:
            raise ValueError("Cannot ignite a non-fuel cell")

        if cell.state != FireState.UNBURNED.value:
            raise ValueError("Cell is not unburned")

        cell.state = FireState.BURNING.value
        self._burn_timer[row][col] = (
            self._compute_cell_burn_duration(row, col)
            if self.enable_propagation
            else 1
        )
        self.metrics.ever_ignited = True
        self.metrics.containment_time_minutes = None
        self.ignition_points.append({"row": row, "col": col})
        self.last_changed_cells.append({
            "row": row,
            "col": col,
            "fire_state": FireState.BURNING.value,
        })
        self._update_metrics()

    def set_non_fuel(self, row: int, col: int) -> None:
        cell = self.grid_manager.get_cell(row, col)

        if cell.state != FireState.UNBURNED.value:
            raise ValueError(
                "Only unburned cells can be marked non-fuel"
            )

        cell.state = FireState.NON_FUEL.value
        self._burn_timer[row][col] = 0
        self._update_metrics()

    def suppress_cell(
        self,
        row: int,
        col: int,
        strength: float = 0.8,
        extinguish_threshold: float = 0.7,
    ) -> dict[str, Any]:
        """
        Apply firefighting suppression at (row, col).
        - On burning cells: reduces burn timer and extinguishes to burned/contained
          if strength >= extinguish_threshold.
        - On unburned cells: builds suppression/firebreak damping against incoming spread.
        """
        cell = self.grid_manager.get_cell(row, col)
        eff = _clamp(_safe_float(strength, 0.8), 0.0, 1.0)
        self._suppression_level[row][col] = _clamp(
            self._suppression_level[row][col] + eff * 0.65,
            0.0,
            0.95,
        )

        extinguished = False
        if cell.state == FireState.BURNING.value:
            if eff >= extinguish_threshold or self._burn_timer[row][col] <= 1:
                cell.state = FireState.BURNED.value
                self._burn_timer[row][col] = 0
                self.metrics.suppressed_cells += 1
                extinguished = True
                self.last_changed_cells.append({
                    "row": row,
                    "col": col,
                    "fire_state": FireState.BURNED.value,
                    "suppressed": True,
                })
            else:
                self._burn_timer[row][col] = max(1, self._burn_timer[row][col] - 1)
            self._update_metrics()
            self._check_containment()

        return {
            "row": row,
            "col": col,
            "state": cell.state,
            "extinguished": extinguished,
            "suppression_level": round(self._suppression_level[row][col], 3),
        }

    def calculate_spread_probability(
        self,
        src_row: int,
        src_col: int,
        dst_row: int,
        dst_col: int,
        step_distance_cells: Optional[float] = None,
    ) -> float:
        """
        Compute physics-informed spread probability from a burning cell
        (src_row, src_col) to an unburned neighbor (dst_row, dst_col) over
        one simulation interval (10 minutes).

        Formula:
            p = clamp(
                BASE_SPREAD_RATE * dt_scale * dist_scale
                * f_fuel * f_moisture * f_wind * f_slope * f_suppression,
                0.0,
                0.98
            )
        """
        dst_cell = self.grid_manager.get_cell(dst_row, dst_col)
        if dst_cell.state != FireState.UNBURNED.value:
            return 0.0

        src_env = self._cell_env(src_row, src_col)
        dst_env = self._cell_env(dst_row, dst_col)

        # Fuel availability (missing defaults conservatively to moderate 0.65)
        veg = _clamp(_safe_float(dst_env.vegetation_density, 0.65), 0.0, 1.0)
        if veg <= 0.01:
            return 0.0

        # Moisture damping
        moist = _clamp(_safe_float(dst_env.moisture, 0.30), 0.0, 1.0)
        f_moisture = math.exp(-self.MOISTURE_DAMPING_K * moist)

        # Neighbor direction vector (row grows South, col grows East)
        dr = dst_row - src_row
        dc = dst_col - src_col
        dist = step_distance_cells if step_distance_cells is not None else math.hypot(dr, dc)
        if dist <= 0.0:
            return 0.0
        dir_r = dr / dist
        dir_c = dc / dist
        dist_scale = 1.0 / dist

        # Wind directional alignment factor
        # Wind bearing (degrees clockwise from North): 0=N(-1,0), 90=E(0,1), 180=S(1,0), 270=W(0,-1)
        wind_speed = _clamp(_safe_float(src_env.wind_speed, 0.0), 0.0, 50.0)
        wind_dir_deg = _safe_float(src_env.wind_direction_degrees, 0.0) % 360.0
        rad = math.radians(wind_dir_deg)
        wind_r = -math.cos(rad)
        wind_c = math.sin(rad)
        cos_align = wind_r * dir_r + wind_c * dir_c  # -1 (upwind) to +1 (downwind)

        if wind_speed > 0.01:
            raw_wind = math.exp(self.WIND_SPEED_COEFF * wind_speed * cos_align)
            f_wind = _clamp(raw_wind, self.WIND_UPWIND_FLOOR, self.WIND_MAX_MULTIPLIER)
        else:
            f_wind = 1.0

        # Slope factor (prefer true elevation difference between src and dst)
        src_elev = src_env.elevation_m
        dst_elev = dst_env.elevation_m
        if (
            src_elev is not None
            and dst_elev is not None
            and not math.isnan(src_elev)
            and not math.isnan(dst_elev)
            and not math.isinf(src_elev)
            and not math.isinf(dst_elev)
        ):
            horiz_dist_m = max(1.0, dist * float(self.cell_size_meters))
            tan_slope = (float(dst_elev) - float(src_elev)) / horiz_dist_m
            f_slope = _clamp(
                math.exp(self.SLOPE_COEFF * tan_slope),
                self.SLOPE_MIN_MULTIPLIER,
                self.SLOPE_MAX_MULTIPLIER,
            )
        else:
            slope_deg = _clamp(_safe_float(dst_env.slope_degrees, 0.0), 0.0, 60.0)
            tan_slope = math.tan(math.radians(slope_deg))
            f_slope = _clamp(1.0 + 0.5 * tan_slope, 1.0, self.SLOPE_MAX_MULTIPLIER)

        # Time interval scaling (normalized to 10 minutes)
        dt_scale = _clamp(self.interval_minutes / 10.0, 0.1, 3.0)

        # Suppression damping
        supp = _clamp(self._suppression_level[dst_row][dst_col], 0.0, 0.98)
        f_suppression = 1.0 - supp

        prob = (
            self.BASE_SPREAD_RATE
            * dt_scale
            * dist_scale
            * veg
            * f_moisture
            * f_wind
            * f_slope
            * f_suppression
        )
        return _clamp(prob, 0.0, 0.98)

    def estimate_next_step_risk_grid(self) -> list[list[float]]:
        """
        Compute combined ignition/spread probability for every unburned cell
        given the current burning frontier:
            P(ignite) = 1 - prod_i (1 - p_i)
        """
        rows, cols = self.grid_manager.rows, self.grid_manager.cols
        not_ignited = [[1.0 for _ in range(cols)] for _ in range(rows)]

        for r in range(rows):
            for c in range(cols):
                if self.grid_manager.get_cell(r, c).state != FireState.BURNING.value:
                    continue
                for dr, dc, dist in NEIGHBOR_OFFSETS:
                    nr, nc = r + dr, c + dc
                    if not self.grid_manager.is_valid_coordinate(nr, nc):
                        continue
                    if self.grid_manager.get_cell(nr, nc).state != FireState.UNBURNED.value:
                        continue
                    p = self.calculate_spread_probability(r, c, nr, nc, dist)
                    if p > 0.0:
                        not_ignited[nr][nc] *= (1.0 - p)

        risk_grid: list[list[float]] = []
        for r in range(rows):
            row_vals: list[float] = []
            for c in range(cols):
                prob = _clamp(1.0 - not_ignited[r][c], 0.0, 1.0)
                row_vals.append(round(prob, 4))
            risk_grid.append(row_vals)
        return risk_grid

    def get_active_burning_cells(self) -> list[tuple[int, int]]:
        burning: list[tuple[int, int]] = []
        for r in range(self.grid_manager.rows):
            for c in range(self.grid_manager.cols):
                if self.grid_manager.get_cell(r, c).state == FireState.BURNING.value:
                    burning.append((r, c))
        return burning

    def get_frontier_targets(self, max_targets: int = 20) -> list[dict[str, Any]]:
        """
        Return highest-risk active burning or threatened perimeter cells
        for firefighting resource allocation.
        """
        rows, cols = self.grid_manager.rows, self.grid_manager.cols
        candidates: list[dict[str, Any]] = []
        risk_grid = self.estimate_next_step_risk_grid() if self.enable_propagation else None

        for r in range(rows):
            for c in range(cols):
                state = self.grid_manager.get_cell(r, c).state
                if state == FireState.BURNING.value:
                    env = self._cell_env(r, c)
                    # Higher priority for actively burning cells with high neighboring fuel/wind
                    veg = _clamp(_safe_float(env.vegetation_density, 0.7), 0.0, 1.0)
                    wind = _clamp(_safe_float(env.wind_speed, 0.0) / 25.0, 0.0, 1.0)
                    local_risk = 0.65 + 0.2 * veg + 0.15 * wind
                    candidates.append({
                        "row": r,
                        "col": c,
                        "priority": round(_clamp(local_risk, 0.0, 1.0), 4),
                        "state": state,
                        "risk_score": round(_clamp(local_risk, 0.0, 1.0), 4),
                    })
                elif state == FireState.UNBURNED.value and risk_grid is not None:
                    p = risk_grid[r][c]
                    if p >= 0.35:
                        candidates.append({
                            "row": r,
                            "col": c,
                            "priority": round(p * 0.9, 4),
                            "state": state,
                            "risk_score": round(p, 4),
                        })

        candidates.sort(key=lambda t: t["priority"], reverse=True)
        return candidates[:max_targets]

    def advance_step(self) -> dict[str, Any]:
        """Advance simulation by exactly one 10-minute step using double buffering."""
        rows, cols = self.grid_manager.rows, self.grid_manager.cols
        changed: list[dict[str, Any]] = []

        if not self.enable_propagation:
            # Legacy deterministic single-step burn transition (preserved for existing tests)
            next_states = [
                [self.grid_manager.get_cell(r, c).state for c in range(cols)]
                for r in range(rows)
            ]
            for r in range(rows):
                for c in range(cols):
                    if next_states[r][c] == FireState.BURNING.value:
                        next_states[r][c] = FireState.BURNED.value
                        self._burn_timer[r][c] = 0
                        changed.append({
                            "row": r,
                            "col": c,
                            "fire_state": FireState.BURNED.value,
                        })

            for r in range(rows):
                for c in range(cols):
                    self.grid_manager.get_cell(r, c).state = next_states[r][c]
        else:
            # Physics-informed double-buffered propagation
            current_states = [
                [self.grid_manager.get_cell(r, c).state for c in range(cols)]
                for r in range(rows)
            ]
            next_states = [row[:] for row in current_states]
            next_timers = [row[:] for row in self._burn_timer]

            # Accumulate combined non-ignition probability for every unburned cell
            not_ignited = [[1.0 for _ in range(cols)] for _ in range(rows)]
            active_burning: list[tuple[int, int]] = []

            for r in range(rows):
                for c in range(cols):
                    if current_states[r][c] != FireState.BURNING.value:
                        continue
                    active_burning.append((r, c))

                    # Decrement burn timer (cells do NOT automatically burn out in 1 step)
                    remaining = max(0, self._burn_timer[r][c] - 1)
                    if remaining <= 0:
                        next_states[r][c] = FireState.BURNED.value
                        next_timers[r][c] = 0
                    else:
                        next_timers[r][c] = remaining

                    # Accumulate spread influence on eligible unburned neighbors
                    for dr, dc, dist in NEIGHBOR_OFFSETS:
                        nr, nc = r + dr, c + dc
                        if not self.grid_manager.is_valid_coordinate(nr, nc):
                            continue
                        if current_states[nr][nc] != FireState.UNBURNED.value:
                            continue
                        p = self.calculate_spread_probability(r, c, nr, nc, dist)
                        if p > 0.0:
                            not_ignited[nr][nc] *= (1.0 - p)

            # Resolve ignitions once per cell (zero update-order bias)
            for r in range(rows):
                for c in range(cols):
                    if current_states[r][c] != FireState.UNBURNED.value:
                        continue
                    combined_prob = _clamp(1.0 - not_ignited[r][c], 0.0, 1.0)
                    if combined_prob <= 0.0:
                        continue
                    if self._rng.random() < combined_prob:
                        next_states[r][c] = FireState.BURNING.value
                        next_timers[r][c] = self._compute_cell_burn_duration(r, c)

            # Commit next state buffer atomically
            for r in range(rows):
                for c in range(cols):
                    if next_states[r][c] != current_states[r][c]:
                        self.grid_manager.get_cell(r, c).state = next_states[r][c]
                        changed.append({
                            "row": r,
                            "col": c,
                            "fire_state": next_states[r][c],
                        })
                    self._burn_timer[r][c] = next_timers[r][c]

        self.last_changed_cells = changed
        self.metrics.current_step += 1
        self._update_metrics()
        self._check_containment()
        return self.get_metrics()

    def _check_containment(self) -> None:
        if (
            self.metrics.ever_ignited
            and self.metrics.total_burning_cells == 0
            and self.metrics.containment_time_minutes is None
        ):
            self.metrics.containment_time_minutes = (
                self.metrics.current_step * self.interval_minutes
            )

    def _update_metrics(self) -> None:
        burning = 0
        burned = 0
        unburned = 0
        non_fuel = 0

        for r in range(self.grid_manager.rows):
            for c in range(self.grid_manager.cols):
                state = self.grid_manager.get_cell(r, c).state
                if state == FireState.BURNING.value:
                    burning += 1
                elif state == FireState.BURNED.value:
                    burned += 1
                elif state == FireState.UNBURNED.value:
                    unburned += 1
                elif state == FireState.NON_FUEL.value:
                    non_fuel += 1

        self.metrics.total_burning_cells = burning
        self.metrics.total_burned_cells = burned
        self.metrics.total_unburned_cells = unburned
        self.metrics.total_non_fuel_cells = non_fuel
        self.metrics.peak_burning_cells = max(self.metrics.peak_burning_cells, burning)
        self.metrics.total_burned_area_hectares = round(
            burned * self.cell_area_hectares, 4
        )

    def get_metrics(self) -> dict[str, Any]:
        return {
            "current_step": self.metrics.current_step,
            "elapsed_minutes": self.metrics.current_step * self.interval_minutes,
            "total_burning_cells": self.metrics.total_burning_cells,
            "total_burned_cells": self.metrics.total_burned_cells,
            "total_burned_area_hectares": self.metrics.total_burned_area_hectares,
            "total_unburned_cells": self.metrics.total_unburned_cells,
            "total_non_fuel_cells": self.metrics.total_non_fuel_cells,
            "peak_burning_cells": self.metrics.peak_burning_cells,
            "suppressed_cells": self.metrics.suppressed_cells,
            "containment_time_minutes": self.metrics.containment_time_minutes,
        }

    def get_model_metadata(self) -> dict[str, Any]:
        return {
            "engine": "cellular_automata_rothermel_inspired",
            "propagation_enabled": self.enable_propagation,
            "interval_minutes": self.interval_minutes,
            "cell_size_meters": self.cell_size_meters,
            "neighborhood": "8-connected (Moore)",
            "double_buffered": True,
            "random_seed": self.seed,
            "equations": {
                "spread_probability": (
                    "p = clamp(base_rate * dt_scale * (1/dist) * fuel * exp(-k_m*moisture) "
                    "* f_wind * f_slope * (1 - suppression), 0.0, 0.98)"
                ),
                "combined_ignition": "P(ignite) = 1 - prod_i(1 - p_i)",
                "wind_factor": "clamp(exp(k_w * wind_speed * cos(wind_dir, neighbor_dir)), 0.25, 3.2)",
                "slope_factor": "clamp(exp(k_s * (elev_dst - elev_src) / horiz_dist_m), 0.55, 2.6)",
            },
            "parameters": {
                "base_spread_rate": self.BASE_SPREAD_RATE,
                "moisture_damping_k": self.MOISTURE_DAMPING_K,
                "wind_speed_coeff": self.WIND_SPEED_COEFF,
                "slope_coeff": self.SLOPE_COEFF,
                "base_burn_duration_steps": self.burn_duration_steps,
            },
            "limitations": [
                "Simplified cellular model suitable for interactive simulation, not calibrated against real-world wildfire spread observations.",
                "Does not model spotting/ember transport, canopy crown-fire transitions, or atmospheric plume feedbacks.",
                "Default burn duration and spread coefficients are heuristic and pending calibration against organiser datasets.",
            ],
        }
