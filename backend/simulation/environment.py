
from dataclasses import dataclass
from typing import Optional


@dataclass
class EnvironmentalCell:

    elevation_m: Optional[float] = None
    slope_degrees: Optional[float] = None
    vegetation_density: Optional[float] = None
    moisture: Optional[float] = None
    wind_speed: Optional[float] = None
    wind_direction_degrees: Optional[float] = None


class EnvironmentManager:

    def __init__(self, rows: int = 64, cols: int = 64):

        self.rows = rows
        self.cols = cols

        self.environment = [
            [
                EnvironmentalCell()
                for _ in range(cols)
            ]
            for _ in range(rows)
        ]

    def validate_coordinates(self, row: int, col: int):

        if not (
            0 <= row < self.rows
            and 0 <= col < self.cols
        ):
            raise ValueError("Invalid environment coordinates")

    def update_cell(
        self,
        row: int,
        col: int,
        elevation_m=None,
        slope_degrees=None,
        vegetation_density=None,
        moisture=None,
        wind_speed=None,
        wind_direction_degrees=None
    ):

        self.validate_coordinates(row, col)

        cell = self.environment[row][col]

        values = {
            "elevation_m": elevation_m,
            "slope_degrees": slope_degrees,
            "vegetation_density": vegetation_density,
            "moisture": moisture,
            "wind_speed": wind_speed,
            "wind_direction_degrees": wind_direction_degrees
        }

        for attribute, value in values.items():

            if value is not None:
                setattr(cell, attribute, value)

    def get_cell(self, row: int, col: int):

        self.validate_coordinates(row, col)

        return self.environment[row][col]

    def get_summary(self):

        return {
            "rows": self.rows,
            "cols": self.cols,
            "total_cells": self.rows * self.cols,
            "environmental_attributes": [
                "elevation_m",
                "slope_degrees",
                "vegetation_density",
                "moisture",
                "wind_speed",
                "wind_direction_degrees"
            ]
        }
