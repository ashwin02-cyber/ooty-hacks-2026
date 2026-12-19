
from dataclasses import dataclass


GRID_SIZE = 64
CELL_SIZE_METERS = 100


@dataclass
class GridCell:
    row: int
    col: int
    state: str = "uninitialized"


class GridManager:

    def __init__(self):
        self.rows = GRID_SIZE
        self.cols = GRID_SIZE

        self.grid = [
            [
                GridCell(row=row, col=col)
                for col in range(self.cols)
            ]
            for row in range(self.rows)
        ]

    def get_cell(self, row: int, col: int) -> GridCell:

        if not self.is_valid_coordinate(row, col):
            raise ValueError("Invalid grid coordinates")

        return self.grid[row][col]

    def is_valid_coordinate(self, row: int, col: int) -> bool:

        return (
            0 <= row < self.rows
            and 0 <= col < self.cols
        )

    def get_neighbors(self, row: int, col: int):

        if not self.is_valid_coordinate(row, col):
            raise ValueError("Invalid grid coordinates")

        directions = [
            (-1, 0),
            (1, 0),
            (0, -1),
            (0, 1)
        ]

        neighbors = []

        for dr, dc in directions:

            nr = row + dr
            nc = col + dc

            if self.is_valid_coordinate(nr, nc):
                neighbors.append(self.grid[nr][nc])

        return neighbors

    def update_cell(
        self,
        row: int,
        col: int,
        state: str
    ):

        cell = self.get_cell(row, col)
        cell.state = state

        return cell

    def initialize_grid(self, default_state: str = "unburned"):
        """
        Initialise all cells with an explicitly selected state.
        Use only when the selected default is appropriate.
        """

        for row in range(self.rows):
            for col in range(self.cols):
                self.grid[row][col].state = default_state

    def get_grid_summary(self):

        return {
            "rows": self.rows,
            "cols": self.cols,
            "total_cells": self.rows * self.cols,
            "cell_size_meters": CELL_SIZE_METERS
        }
