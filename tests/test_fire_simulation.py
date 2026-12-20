"""
Unit tests for Mission 01 (The Fireline) wildfire spread simulation engine.

All environmental grids and scenarios in this file are SYNTHETIC TEST INPUTS
constructed to verify simulation mechanics, not organiser or field datasets.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVICE_DIR = PROJECT_ROOT / "ai-service"

if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from simulation import (
    CELL_AREA_HA,
    CELL_AREA_KM2,
    CELL_AREA_M2,
    CELL_RESOLUTION_M,
    GRID_SIZE,
    TIMESTEP_MINUTES,
    CellState,
    EnvironmentConfig,
    SimulationValidationError,
    WildfireSimulation,
)


def test_grid_and_resolution_constants():
    assert GRID_SIZE == 64
    assert CELL_RESOLUTION_M == 100.0
    assert CELL_AREA_M2 == 10_000.0
    assert CELL_AREA_HA == 1.0
    assert CELL_AREA_KM2 == 0.01
    assert TIMESTEP_MINUTES == 10

    sim = WildfireSimulation(ignition_cells=[(32, 32)], seed=42)
    state = sim.current_state
    assert state.grid.shape == (64, 64)
    assert state.step == 0
    assert state.elapsed_minutes == 0
    assert state.active_fire_count == 1
    assert state.burned_count == 0
    assert state.unburned_count == (64 * 64) - 1
    assert state.total_affected_count == 1
    assert state.burned_area_m2 == 10_000.0
    assert state.burned_area_ha == 1.0
    assert state.burned_area_km2 == pytest.approx(0.01)


def test_fire_propagation_over_time_and_area_tracking():
    # Synthetic uniform environment
    env = EnvironmentConfig(
        elevation_m=0.0,
        fuel_density=0.9,
        fuel_moisture=0.1,
        wind_speed_mps=6.0,
        wind_direction_deg=270.0,
        base_spread_prob=0.5,
        burn_duration_steps=1,
    )
    sim = WildfireSimulation(environment=env, ignition_cells=[(32, 32)], seed=123)
    results = sim.run(steps=6)

    assert len(results) == 6
    assert sim.step_count == 6
    assert len(sim.history) == 7  # step 0 + 6 steps
    assert results[-1].step == 6
    assert results[-1].elapsed_minutes == 60
    assert results[-1].burned_count >= 1
    assert (32, 32) in results[-1].burned_cells
    assert results[-1].total_affected_count > 1
    assert results[-1].burned_area_m2 == results[-1].total_affected_count * 10_000.0
    assert results[-1].burned_area_ha == float(results[-1].total_affected_count)
    assert results[-1].burned_area_km2 == pytest.approx(
        results[-1].total_affected_count * 0.01
    )

    # Monotonic non-decreasing affected area
    areas = [r.burned_area_ha for r in sim.history]
    assert areas == sorted(areas)


def test_wind_direction_and_speed_bias_spread_downwind():
    # Synthetic flat terrain with strong West wind (270 deg -> blows East, +col)
    env_west_wind = EnvironmentConfig(
        elevation_m=0.0,
        fuel_density=0.8,
        fuel_moisture=0.1,
        wind_speed_mps=18.0,
        wind_direction_deg=270.0,
        base_spread_prob=0.35,
    )
    sim = WildfireSimulation(environment=env_west_wind, ignition_cells=[(32, 32)], seed=7)
    final = sim.run(steps=12)[-1]

    affected = np.argwhere(final.grid != CellState.UNBURNED)
    east_of_ignition = np.sum(affected[:, 1] > 32)
    west_of_ignition = np.sum(affected[:, 1] < 32)
    assert east_of_ignition > west_of_ignition

    # Higher wind speed produces greater downwind reach than calm air
    env_calm = EnvironmentConfig(
        elevation_m=0.0,
        fuel_density=0.8,
        fuel_moisture=0.1,
        wind_speed_mps=0.0,
        wind_direction_deg=270.0,
        base_spread_prob=0.35,
    )
    calm_final = WildfireSimulation(environment=env_calm, ignition_cells=[(32, 32)], seed=7).run(
        steps=12
    )[-1]
    calm_affected = np.argwhere(calm_final.grid != CellState.UNBURNED)
    assert int(np.max(affected[:, 1])) > int(np.max(calm_affected[:, 1]))


def test_terrain_slope_favors_uphill_spread():
    # Synthetic elevation ramp: elevation increases toward East (+col), 40 m per cell (40% slope)
    cols = np.arange(GRID_SIZE, dtype=np.float64)
    synthetic_elevation = np.tile(cols * 40.0, (GRID_SIZE, 1))

    env = EnvironmentConfig(
        elevation_m=synthetic_elevation,
        fuel_density=0.8,
        fuel_moisture=0.15,
        wind_speed_mps=0.0,
        base_spread_prob=0.25,
    )
    sim = WildfireSimulation(environment=env, ignition_cells=[(32, 32)], seed=11)
    final = sim.run(steps=10)[-1]

    affected = np.argwhere(final.grid != CellState.UNBURNED)
    uphill_cells = np.sum(affected[:, 1] > 32)
    downhill_cells = np.sum(affected[:, 1] < 32)
    assert uphill_cells > downhill_cells


def test_fuel_density_and_firebreak_behavior():
    # Synthetic fuel grid with a zero-fuel firebreak at col == 34
    synthetic_fuel = np.full((GRID_SIZE, GRID_SIZE), 0.9, dtype=np.float64)
    synthetic_fuel[:, 34] = 0.0

    env = EnvironmentConfig(
        fuel_density=synthetic_fuel,
        fuel_moisture=0.1,
        wind_speed_mps=15.0,
        wind_direction_deg=270.0,
        base_spread_prob=0.5,
    )
    sim = WildfireSimulation(environment=env, ignition_cells=[(32, 32)], seed=5)
    final = sim.run(steps=15)[-1]

    # Fire must not cross the zero-fuel firebreak at col 34
    assert np.all(final.grid[:, 34:] == CellState.UNBURNED)

    # Higher fuel density burns more area than sparse fuel
    sparse_env = EnvironmentConfig(
        fuel_density=0.2,
        fuel_moisture=0.1,
        wind_speed_mps=5.0,
        base_spread_prob=0.4,
        burn_duration_steps=2,
    )
    dense_env = EnvironmentConfig(
        fuel_density=0.95,
        fuel_moisture=0.1,
        wind_speed_mps=5.0,
        base_spread_prob=0.4,
        burn_duration_steps=2,
    )
    sparse_area = WildfireSimulation(sparse_env, seed=42).run(steps=10)[-1].burned_area_ha
    dense_area = WildfireSimulation(dense_env, seed=42).run(steps=10)[-1].burned_area_ha
    assert dense_area > sparse_area


def test_fuel_moisture_damps_and_extinguishes_spread():
    dry_env = EnvironmentConfig(fuel_density=0.8, fuel_moisture=0.05, base_spread_prob=0.45)
    damp_env = EnvironmentConfig(fuel_density=0.8, fuel_moisture=0.65, base_spread_prob=0.45)
    saturated_env = EnvironmentConfig(fuel_density=0.8, fuel_moisture=0.90, base_spread_prob=0.45)

    dry_area = WildfireSimulation(dry_env, seed=21).run(steps=10)[-1].burned_area_ha
    damp_area = WildfireSimulation(damp_env, seed=21).run(steps=10)[-1].burned_area_ha
    saturated_results = WildfireSimulation(saturated_env, seed=21).run(
        steps=5, stop_when_extinguished=True
    )

    assert dry_area > damp_area
    # At moisture >= moisture_extinction (0.85), only the initial ignition cell burns out
    assert saturated_results[-1].total_affected_count == 1
    assert saturated_results[-1].active_fire_count == 0
    assert saturated_results[-1].burned_count == 1


def test_reproducibility_with_seed():
    env = EnvironmentConfig(
        fuel_density=0.75,
        fuel_moisture=0.2,
        wind_speed_mps=8.0,
        wind_direction_deg=225.0,
        base_spread_prob=0.4,
    )
    sim_a = WildfireSimulation(environment=env, ignition_cells=[(20, 20)], seed=2026)
    sim_b = WildfireSimulation(environment=env, ignition_cells=[(20, 20)], seed=2026)
    sim_c = WildfireSimulation(environment=env, ignition_cells=[(20, 20)], seed=9999)

    res_a = sim_a.run(steps=10)
    res_b = sim_b.run(steps=10)
    res_c = sim_c.run(steps=10)

    for step_a, step_b in zip(res_a, res_b):
        assert np.array_equal(step_a.grid, step_b.grid)
        assert step_a.active_fire_cells == step_b.active_fire_cells
        assert step_a.burned_cells == step_b.burned_cells

    # Different seeds should produce distinct stochastic trajectories
    assert not np.array_equal(res_a[-1].grid, res_c[-1].grid)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"elevation_m": np.zeros((32, 32))},
        {"fuel_density": np.zeros((64, 63))},
        {"fuel_density": -0.1},
        {"fuel_density": 1.2},
        {"fuel_moisture": -0.05},
        {"fuel_moisture": 1.5},
        {"elevation_m": math.nan},
        {"wind_speed_mps": -2.0},
        {"wind_speed_mps": math.inf},
        {"wind_direction_deg": math.nan},
        {"base_spread_prob": 1.5},
        {"moisture_extinction": 0.0},
        {"burn_duration_steps": 0},
    ],
)
def test_invalid_environment_inputs_raise_validation_error(kwargs):
    with pytest.raises(SimulationValidationError):
        EnvironmentConfig(**kwargs)


@pytest.mark.parametrize(
    "ignition_cells",
    [
        [],
        [(-1, 10)],
        [(64, 10)],
        [(10, 64)],
        [(10.5, 20)],
        [(True, 20)],
        "32,32",
    ],
)
def test_invalid_ignition_cells_raise_validation_error(ignition_cells):
    with pytest.raises(SimulationValidationError):
        WildfireSimulation(ignition_cells=ignition_cells, seed=1)


def test_invalid_run_steps_raises_validation_error():
    sim = WildfireSimulation(seed=1)
    with pytest.raises(SimulationValidationError):
        sim.run(steps=-1)
    with pytest.raises(SimulationValidationError):
        sim.run(steps=True)
