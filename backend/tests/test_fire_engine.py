
import unittest

from backend.simulation.grid_manager import GridManager
from backend.simulation.fire_engine import FireEngine, FireState


class TestFireEngine(unittest.TestCase):

    def setUp(self):
        self.grid = GridManager()

        # Initialise cells for the Fire Engine.
        for row in range(64):
            for col in range(64):
                self.grid.update_cell(
                    row, col, FireState.UNBURNED.value
                )

        self.engine = FireEngine(self.grid)

    def test_ignite_cell(self):

        self.engine.ignite_cell(10, 10)

        cell = self.grid.get_cell(10, 10)

        self.assertEqual(
            cell.state,
            FireState.BURNING.value
        )

    def test_cannot_ignite_non_fuel(self):

        self.engine.set_non_fuel(5, 5)

        with self.assertRaises(ValueError):
            self.engine.ignite_cell(5, 5)

    def test_cannot_ignite_already_burning_cell(self):

        self.engine.ignite_cell(10, 10)

        with self.assertRaises(ValueError):
            self.engine.ignite_cell(10, 10)

    def test_advance_step(self):

        self.engine.ignite_cell(10, 10)

        metrics = self.engine.advance_step()

        self.assertEqual(metrics["current_step"], 1)
        self.assertEqual(metrics["elapsed_minutes"], 10)
        self.assertEqual(metrics["total_burned_cells"], 1)
        self.assertEqual(metrics["total_burning_cells"], 0)

    def test_burned_area_calculation(self):

        self.engine.ignite_cell(10, 10)
        self.engine.advance_step()

        metrics = self.engine.get_metrics()

        self.assertEqual(
            metrics["total_burned_area_hectares"],
            1.0
        )

    def test_multiple_ignitions(self):

        self.engine.ignite_cell(10, 10)
        self.engine.ignite_cell(11, 11)

        self.assertEqual(
            self.engine.get_metrics()["total_burning_cells"],
            2
        )


if __name__ == "__main__":
    unittest.main()
