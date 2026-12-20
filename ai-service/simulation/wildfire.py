"""
Mission 01 (The Fireline) — Offline 2D Cellular-Automaton Wildfire Spread Engine.

Assumptions & Limitations:
- Fixed 64 x 64 grid at 100 m cell resolution (1.0 ha / 0.01 km^2 per cell) and
  10-minute discrete simulation timesteps.
- Simplified cellular-automaton spread model inspired by empirical Rothermel/slope
  factors; NOT calibrated against field observations or scientifically validated.
- Wind speed and direction are spatially uniform and constant during a single run.
- No long-range ember spotting, crown-fire transitions, or suppression actions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import IntEnum
from typing import Iterable, Sequence

import numpy as np

GRID_SIZE: int = 64
CELL_RESOLUTION_M: float = 100.0
CELL_AREA_M2: float = CELL_RESOLUTION_M * CELL_RESOLUTION_M
CELL_AREA_HA: float = CELL_AREA_M2 / 10_000.0
CELL_AREA_KM2: float = CELL_AREA_M2 / 1_000_000.0
TIMESTEP_MINUTES: int = 10

# Moore neighborhood offsets: (d_row, d_col, distance_m)
# Row 0 is North, increasing row goes South; Col 0 is West, increasing col goes East.
_NEIGHBORS: tuple[tuple[int, int, float], ...] = (
    (-1, 0, CELL_RESOLUTION_M),
    (1, 0, CELL_RESOLUTION_M),
    (0, -1, CELL_RESOLUTION_M),
    (0, 1, CELL_RESOLUTION_M),
    (-1, -1, CELL_RESOLUTION_M * math.sqrt(2.0)),
    (-1, 1, CELL_RESOLUTION_M * math.sqrt(2.0)),
    (1, -1, CELL_RESOLUTION_M * math.sqrt(2.0)),
    (1, 1, CELL_RESOLUTION_M * math.sqrt(2.0)),
)


class SimulationValidationError(ValueError):
    """Raised when simulation inputs or environment grids fail validation."""


class CellState(IntEnum):
    """Discrete fire state for each 100 m x 100 m grid cell."""

    UNBURNED = 0
    BURNING = 1
    BURNED = 2


def _coerce_grid(
    value: float | np.ndarray | Sequence[Sequence[float]],
    name: str,
    min_val: float | None = None,
    max_val: float | None = None,
) -> np.ndarray:
    """Convert a scalar or 2D array-like into a validated float64 (64, 64) array."""
    if np.isscalar(value):
        scalar = float(value)
        if not math.isfinite(scalar):
            raise SimulationValidationError(f"{name} must be finite, got {value!r}.")
        arr = np.full((GRID_SIZE, GRID_SIZE), scalar, dtype=np.float64)
    else:
        try:
            arr = np.asarray(value, dtype=np.float64)
        except (TypeError, ValueError) as exc:
            raise SimulationValidationError(
                f"{name} must be a scalar or 64x64 numeric array."
            ) from exc

        if arr.shape != (GRID_SIZE, GRID_SIZE):
            raise SimulationValidationError(
                f"{name} must have shape ({GRID_SIZE}, {GRID_SIZE}), got {arr.shape}."
            )
        if not np.all(np.isfinite(arr)):
            raise SimulationValidationError(f"{name} contains non-finite (NaN/inf) values.")
        arr = arr.copy()

    if min_val is not None and np.any(arr < min_val):
        raise SimulationValidationError(f"{name} values must be >= {min_val}.")
    if max_val is not None and np.any(arr > max_val):
        raise SimulationValidationError(f"{name} values must be <= {max_val}.")

    return arr


@dataclass(frozen=True)
class EnvironmentConfig:
    """
    Configurable environmental inputs for the 64x64 wildfire spread simulation.

    Attributes:
        elevation_m: Terrain elevation in meters (scalar or 64x64 array).
        fuel_density: Normalized vegetation/fuel density in [0.0, 1.0] (0 = firebreak).
        fuel_moisture: Normalized fuel moisture in [0.0, 1.0] (0 = dry, 1 = saturated).
        wind_speed_mps: Wind speed in meters per second (>= 0.0).
        wind_direction_deg: Meteorological wind direction in degrees [0, 360) indicating
            where the wind blows FROM (0=North->South, 90=East->West,
            180=South->North, 270=West->East).
        base_spread_prob: Baseline per-step neighbor ignition probability in [0.0, 1.0].
        moisture_extinction: Fuel moisture threshold in (0.0, 1.0] above which cells
            cannot ignite.
        burn_duration_steps: Number of 10-minute steps a cell stays BURNING before
            becoming BURNED (>= 1).
    """

    elevation_m: float | np.ndarray | Sequence[Sequence[float]] = 0.0
    fuel_density: float | np.ndarray | Sequence[Sequence[float]] = 0.7
    fuel_moisture: float | np.ndarray | Sequence[Sequence[float]] = 0.2
    wind_speed_mps: float = 5.0
    wind_direction_deg: float = 270.0
    base_spread_prob: float = 0.35
    moisture_extinction: float = 0.85
    burn_duration_steps: int = 1

    def __post_init__(self) -> None:
        elev = _coerce_grid(self.elevation_m, "elevation_m")
        fuel = _coerce_grid(self.fuel_density, "fuel_density", min_val=0.0, max_val=1.0)
        moist = _coerce_grid(self.fuel_moisture, "fuel_moisture", min_val=0.0, max_val=1.0)

        if isinstance(self.wind_speed_mps, bool) or not isinstance(
            self.wind_speed_mps, (int, float)
        ):
            raise SimulationValidationError("wind_speed_mps must be a real number.")
        wind_speed = float(self.wind_speed_mps)
        if not math.isfinite(wind_speed) or wind_speed < 0.0:
            raise SimulationValidationError("wind_speed_mps must be finite and >= 0.0.")

        if isinstance(self.wind_direction_deg, bool) or not isinstance(
            self.wind_direction_deg, (int, float)
        ):
            raise SimulationValidationError("wind_direction_deg must be a real number.")
        wind_dir = float(self.wind_direction_deg)
        if not math.isfinite(wind_dir):
            raise SimulationValidationError("wind_direction_deg must be finite.")
        wind_dir = wind_dir % 360.0

        if isinstance(self.base_spread_prob, bool) or not isinstance(
            self.base_spread_prob, (int, float)
        ):
            raise SimulationValidationError("base_spread_prob must be a real number.")
        base_prob = float(self.base_spread_prob)
        if not math.isfinite(base_prob) or not (0.0 <= base_prob <= 1.0):
            raise SimulationValidationError("base_spread_prob must be in [0.0, 1.0].")

        if isinstance(self.moisture_extinction, bool) or not isinstance(
            self.moisture_extinction, (int, float)
        ):
            raise SimulationValidationError("moisture_extinction must be a real number.")
        moist_ext = float(self.moisture_extinction)
        if not math.isfinite(moist_ext) or not (0.0 < moist_ext <= 1.0):
            raise SimulationValidationError("moisture_extinction must be in (0.0, 1.0].")

        if isinstance(self.burn_duration_steps, bool) or not isinstance(
            self.burn_duration_steps, int
        ):
            raise SimulationValidationError("burn_duration_steps must be an integer >= 1.")
        if self.burn_duration_steps < 1:
            raise SimulationValidationError("burn_duration_steps must be >= 1.")

        object.__setattr__(self, "elevation_m", elev)
        object.__setattr__(self, "fuel_density", fuel)
        object.__setattr__(self, "fuel_moisture", moist)
        object.__setattr__(self, "wind_speed_mps", wind_speed)
        object.__setattr__(self, "wind_direction_deg", wind_dir)
        object.__setattr__(self, "base_spread_prob", base_prob)
        object.__setattr__(self, "moisture_extinction", moist_ext)


@dataclass(frozen=True)
class SimulationStepResult:
    """Snapshot of simulation state and area metrics at a given timestep."""

    step: int
    elapsed_minutes: int
    active_fire_count: int
    burned_count: int
    unburned_count: int
    total_affected_count: int
    burned_area_m2: float
    burned_area_ha: float
    burned_area_km2: float
    active_fire_cells: tuple[tuple[int, int], ...]
    burned_cells: tuple[tuple[int, int], ...]
    grid: np.ndarray


class WildfireSimulation:
    """
    Offline 64x64 cellular-automaton wildfire spread simulator.

    Each cell represents 100 m x 100 m (1.0 hectare) and each step advances
    simulation time by 10 minutes.
    """

    def __init__(
        self,
        environment: EnvironmentConfig | None = None,
        ignition_cells: Iterable[tuple[int, int]] = ((GRID_SIZE // 2, GRID_SIZE // 2),),
        seed: int | None = None,
    ) -> None:
        self.environment = environment if environment is not None else EnvironmentConfig()
        self.seed = seed
        self._rng = np.random.default_rng(seed)

        validated_ignitions = self._validate_ignition_cells(ignition_cells)
        self._grid = np.full((GRID_SIZE, GRID_SIZE), CellState.UNBURNED, dtype=np.int8)
        self._burn_age = np.zeros((GRID_SIZE, GRID_SIZE), dtype=np.int32)

        for r, c in validated_ignitions:
            self._grid[r, c] = CellState.BURNING
            self._burn_age[r, c] = 0

        self._step_count = 0
        self._wind_vec = self._compute_wind_vector(self.environment.wind_direction_deg)
        self._history: list[SimulationStepResult] = [self._snapshot()]

    @staticmethod
    def _validate_ignition_cells(
        ignition_cells: Iterable[tuple[int, int]],
    ) -> list[tuple[int, int]]:
        if isinstance(ignition_cells, (str, bytes)):
            raise SimulationValidationError("ignition_cells must be an iterable of (row, col) pairs.")
        try:
            cells = list(ignition_cells)
        except TypeError as exc:
            raise SimulationValidationError("ignition_cells must be iterable.") from exc

        if not cells:
            raise SimulationValidationError("At least one ignition cell must be provided.")

        validated: list[tuple[int, int]] = []
        for cell in cells:
            if not isinstance(cell, (tuple, list)) or len(cell) != 2:
                raise SimulationValidationError(
                    f"Each ignition cell must be a (row, col) pair, got {cell!r}."
                )
            r, c = cell
            if (
                isinstance(r, bool)
                or isinstance(c, bool)
                or not isinstance(r, (int, np.integer))
                or not isinstance(c, (int, np.integer))
            ):
                raise SimulationValidationError(
                    f"Ignition coordinates must be integers, got {cell!r}."
                )
            ri, ci = int(r), int(c)
            if not (0 <= ri < GRID_SIZE and 0 <= ci < GRID_SIZE):
                raise SimulationValidationError(
                    f"Ignition cell ({ri}, {ci}) is outside the {GRID_SIZE}x{GRID_SIZE} grid."
                )
            validated.append((ri, ci))
        return validated

    @staticmethod
    def _compute_wind_vector(wind_direction_deg: float) -> tuple[float, float]:
        """
        Convert meteorological 'from' bearing (deg) into a unit (d_row, d_col) vector
        pointing in the direction the wind is blowing TOWARD.

        0 deg (from North) -> blowing South (+1, 0)
        90 deg (from East) -> blowing West (0, -1)
        180 deg (from South) -> blowing North (-1, 0)
        270 deg (from West) -> blowing East (0, +1)
        """
        rad = math.radians(wind_direction_deg)
        d_row = math.cos(rad)
        d_col = -math.sin(rad)
        return (d_row, d_col)

    @property
    def step_count(self) -> int:
        return self._step_count

    @property
    def history(self) -> list[SimulationStepResult]:
        return list(self._history)

    @property
    def current_state(self) -> SimulationStepResult:
        return self._history[-1]

    def _snapshot(self) -> SimulationStepResult:
        burning_coords = tuple(
            (int(r), int(c)) for r, c in np.argwhere(self._grid == CellState.BURNING)
        )
        burned_coords = tuple(
            (int(r), int(c)) for r, c in np.argwhere(self._grid == CellState.BURNED)
        )
        active_count = len(burning_coords)
        burned_count = len(burned_coords)
        unburned_count = int(np.sum(self._grid == CellState.UNBURNED))
        # Both currently burning and already burned cells represent fire-affected area.
        affected_count = active_count + burned_count

        return SimulationStepResult(
            step=self._step_count,
            elapsed_minutes=self._step_count * TIMESTEP_MINUTES,
            active_fire_count=active_count,
            burned_count=burned_count,
            unburned_count=unburned_count,
            total_affected_count=affected_count,
            burned_area_m2=affected_count * CELL_AREA_M2,
            burned_area_ha=affected_count * CELL_AREA_HA,
            burned_area_km2=affected_count * CELL_AREA_KM2,
            active_fire_cells=burning_coords,
            burned_cells=burned_coords,
            grid=self._grid.copy(),
        )

    def _ignition_probability(
        self,
        src_row: int,
        src_col: int,
        dst_row: int,
        dst_col: int,
        dist_m: float,
    ) -> float:
        env = self.environment
        fuel = float(env.fuel_density[dst_row, dst_col])
        moisture = float(env.fuel_moisture[dst_row, dst_col])

        if fuel <= 0.0 or moisture >= env.moisture_extinction:
            return 0.0

        dist_factor = CELL_RESOLUTION_M / dist_m
        moisture_factor = max(0.0, 1.0 - (moisture / env.moisture_extinction))

        # Unit vector from burning source to candidate neighbor
        u_row = (dst_row - src_row) * CELL_RESOLUTION_M / dist_m
        u_col = (dst_col - src_col) * CELL_RESOLUTION_M / dist_m
        cos_theta = u_row * self._wind_vec[0] + u_col * self._wind_vec[1]
        wind_factor = math.exp(0.06 * env.wind_speed_mps * cos_theta)

        # Uphill spread (positive elevation gain) accelerates fire; downhill slows it.
        delta_h = float(env.elevation_m[dst_row, dst_col] - env.elevation_m[src_row, src_col])
        slope = max(-1.0, min(1.0, delta_h / dist_m))
        slope_factor = math.exp(2.0 * slope)

        prob = (
            env.base_spread_prob
            * dist_factor
            * fuel
            * moisture_factor
            * wind_factor
            * slope_factor
        )
        return max(0.0, min(1.0, prob))

    def step(self) -> SimulationStepResult:
        """Advance the wildfire simulation by one 10-minute timestep."""
        burning_cells = np.argwhere(self._grid == CellState.BURNING)
        newly_ignited: list[tuple[int, int]] = []

        for r_np, c_np in burning_cells:
            r, c = int(r_np), int(c_np)
            for dr, dc, dist_m in _NEIGHBORS:
                nr, nc = r + dr, c + dc
                if not (0 <= nr < GRID_SIZE and 0 <= nc < GRID_SIZE):
                    continue
                if self._grid[nr, nc] != CellState.UNBURNED:
                    continue

                prob = self._ignition_probability(r, c, nr, nc, dist_m)
                if prob > 0.0 and self._rng.random() < prob:
                    newly_ignited.append((nr, nc))

        # Age existing burning cells and transition exhausted ones to BURNED.
        for r_np, c_np in burning_cells:
            r, c = int(r_np), int(c_np)
            self._burn_age[r, c] += 1
            if self._burn_age[r, c] >= self.environment.burn_duration_steps:
                self._grid[r, c] = CellState.BURNED

        for nr, nc in newly_ignited:
            if self._grid[nr, nc] == CellState.UNBURNED:
                self._grid[nr, nc] = CellState.BURNING
                self._burn_age[nr, nc] = 0

        self._step_count += 1
        snapshot = self._snapshot()
        self._history.append(snapshot)
        return snapshot

    def run(self, steps: int, stop_when_extinguished: bool = False) -> list[SimulationStepResult]:
        """Advance the simulation by `steps` 10-minute timesteps."""
        if isinstance(steps, bool) or not isinstance(steps, int) or steps < 0:
            raise SimulationValidationError("steps must be a non-negative integer.")

        results: list[SimulationStepResult] = []
        for _ in range(steps):
            if stop_when_extinguished and self.current_state.active_fire_count == 0:
                break
            results.append(self.step())
        return results
