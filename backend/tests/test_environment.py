
import unittest

from backend.simulation.environment import EnvironmentManager


class TestEnvironmentManager(unittest.TestCase):

    def setUp(self):
        self.environment = EnvironmentManager()

    def test_grid_dimensions(self):

        summary = self.environment.get_summary()

        self.assertEqual(summary["rows"], 64)
        self.assertEqual(summary["cols"], 64)
        self.assertEqual(summary["total_cells"], 4096)

    def test_default_values_are_missing(self):

        cell = self.environment.get_cell(0, 0)

        self.assertIsNone(cell.elevation_m)
        self.assertIsNone(cell.moisture)

    def test_update_environmental_values(self):

        self.environment.update_cell(
            10,
            10,
            elevation_m=500,
            slope_degrees=15,
            vegetation_density=0.7,
            moisture=0.3,
            wind_speed=12,
            wind_direction_degrees=90
        )

        cell = self.environment.get_cell(10, 10)

        self.assertEqual(cell.elevation_m, 500)
        self.assertEqual(cell.slope_degrees, 15)
        self.assertEqual(cell.vegetation_density, 0.7)
        self.assertEqual(cell.moisture, 0.3)

    def test_update_preserves_other_attributes(self):

        self.environment.update_cell(
            5, 5,
            elevation_m=300,
            moisture=0.4
        )

        self.environment.update_cell(
            5, 5,
            wind_speed=8
        )

        cell = self.environment.get_cell(5, 5)

        self.assertEqual(cell.elevation_m, 300)
        self.assertEqual(cell.moisture, 0.4)
        self.assertEqual(cell.wind_speed, 8)

    def test_invalid_coordinates(self):

        with self.assertRaises(ValueError):
            self.environment.get_cell(64, 64)

    def test_summary_attributes(self):

        summary = self.environment.get_summary()

        self.assertEqual(
            len(summary["environmental_attributes"]),
            6
        )


if __name__ == "__main__":
    unittest.main()
