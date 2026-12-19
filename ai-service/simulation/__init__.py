"""
Modular offline wildfire spread simulation package for Mission 01 (The Fireline).
"""

from simulation.wildfire import (
    CELL_AREA_HA,
    CELL_AREA_KM2,
    CELL_AREA_M2,
    CELL_RESOLUTION_M,
    GRID_SIZE,
    TIMESTEP_MINUTES,
    CellState,
    EnvironmentConfig,
    SimulationStepResult,
    SimulationValidationError,
    WildfireSimulation,
)

__all__ = [
    "CELL_AREA_HA",
    "CELL_AREA_KM2",
    "CELL_AREA_M2",
    "CELL_RESOLUTION_M",
    "GRID_SIZE",
    "TIMESTEP_MINUTES",
    "CellState",
    "EnvironmentConfig",
    "SimulationStepResult",
    "SimulationValidationError",
    "WildfireSimulation",
]
