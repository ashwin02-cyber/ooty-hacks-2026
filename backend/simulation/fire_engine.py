
from enum import Enum
from dataclasses import dataclass

from backend.simulation.grid_manager import GridManager


class FireState(str, Enum):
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


class FireEngine:

    def __init__(self, grid_manager: GridManager):

        self.grid_manager = grid_manager
        self.metrics = SimulationMetrics()

        self.interval_minutes = 10
        self.cell_area_hectares = 1.0

    def ignite_cell(self, row: int, col: int):

        cell = self.grid_manager.get_cell(row, col)

        if cell.state == FireState.NON_FUEL.value:
            raise ValueError("Cannot ignite a non-fuel cell")

        if cell.state != FireState.UNBURNED.value:
            raise ValueError("Cell is not unburned")

        cell.state = FireState.BURNING.value

        self._update_metrics()

    def set_non_fuel(self, row: int, col: int):

        cell = self.grid_manager.get_cell(row, col)

        if cell.state != FireState.UNBURNED.value:
            raise ValueError(
                "Only unburned cells can be marked non-fuel"
            )

        cell.state = FireState.NON_FUEL.value

        self._update_metrics()

    def advance_step(self):

        for row in range(self.grid_manager.rows):

            for col in range(self.grid_manager.cols):

                cell = self.grid_manager.get_cell(row, col)

                if cell.state == FireState.BURNING.value:
                    cell.state = FireState.BURNED.value

        self.metrics.current_step += 1

        self._update_metrics()

        return self.get_metrics()

    def _update_metrics(self):

        burning = 0
        burned = 0

        for row in range(self.grid_manager.rows):

            for col in range(self.grid_manager.cols):

                state = self.grid_manager.get_cell(row, col).state

                if state == FireState.BURNING.value:
                    burning += 1

                elif state == FireState.BURNED.value:
                    burned += 1

        self.metrics.total_burning_cells = burning
        self.metrics.total_burned_cells = burned

        self.metrics.total_burned_area_hectares = (
            burned * self.cell_area_hectares
        )

    def get_metrics(self):

        return {
            "current_step": self.metrics.current_step,
            "elapsed_minutes": (
                self.metrics.current_step * self.interval_minutes
            ),
            "total_burning_cells": self.metrics.total_burning_cells,
            "total_burned_cells": self.metrics.total_burned_cells,
            "total_burned_area_hectares": (
                self.metrics.total_burned_area_hectares
            )
        }
