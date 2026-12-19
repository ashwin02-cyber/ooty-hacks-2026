
import unittest

from backend.simulation.grid_manager import GridManager


class TestGridManager(unittest.TestCase):

    def setUp(self):
        self.manager = GridManager()

    def test_grid_dimensions(self):
        summary = self.manager.get_grid_summary()

        self.assertEqual(summary["rows"], 64)
        self.assertEqual(summary["cols"], 64)
        self.assertEqual(summary["total_cells"], 4096)

    def test_valid_coordinates(self):
        self.assertTrue(
            self.manager.is_valid_coordinate(0, 0)
        )

        self.assertTrue(
            self.manager.is_valid_coordinate(63, 63)
        )

    def test_invalid_coordinates(self):
        self.assertFalse(
            self.manager.is_valid_coordinate(64, 64)
        )

    def test_neighbor_lookup(self):
        neighbors = self.manager.get_neighbors(10, 10)

        self.assertEqual(len(neighbors), 4)

    def test_corner_neighbor_lookup(self):
        neighbors = self.manager.get_neighbors(0, 0)

        self.assertEqual(len(neighbors), 2)

    def test_cell_update(self):
        self.manager.update_cell(5, 5, "test")

        cell = self.manager.get_cell(5, 5)

        self.assertEqual(cell.state, "test")

    def test_initialize_grid(self):
        self.manager.initialize_grid("unburned")

        cell = self.manager.get_cell(10, 10)

        self.assertEqual(cell.state, "unburned")


if __name__ == "__main__":
    unittest.main()
