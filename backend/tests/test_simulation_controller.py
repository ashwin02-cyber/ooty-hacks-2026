
import unittest

from backend.simulation.simulation_controller import (
    SimulationController
)


class TestSimulationController(unittest.TestCase):

    def setUp(self):
        self.controller = SimulationController()

    def test_create_simulation(self):
        result = self.controller.create_simulation("SIM-001")

        self.assertEqual(result["simulation_id"], "SIM-001")
        self.assertEqual(result["grid"]["total_cells"], 4096)

    def test_ignite_cell(self):
        self.controller.create_simulation("SIM-001")

        self.controller.ignite_cell(10, 10)

        metrics = self.controller.fire_engine.get_metrics()

        self.assertEqual(metrics["total_burning_cells"], 1)

    def test_start_simulation(self):
        self.controller.create_simulation("SIM-001")

        result = self.controller.start_simulation()

        self.assertEqual(result["status"], "running")

    def test_advance_step(self):
        self.controller.create_simulation("SIM-001")
        self.controller.ignite_cell(10, 10)
        self.controller.start_simulation()

        result = self.controller.advance_step()

        self.assertEqual(result["current_step"], 1)
        self.assertEqual(result["elapsed_minutes"], 10)

    def test_pause_simulation(self):
        self.controller.create_simulation("SIM-001")
        self.controller.start_simulation()

        result = self.controller.pause_simulation()

        self.assertEqual(result["status"], "paused")

    def test_cannot_advance_without_starting(self):
        self.controller.create_simulation("SIM-001")

        with self.assertRaises(ValueError):
            self.controller.advance_step()

    def test_duplicate_controller_simulation(self):
        self.controller.create_simulation("SIM-001")

        with self.assertRaises(ValueError):
            self.controller.create_simulation("SIM-002")


if __name__ == "__main__":
    unittest.main()
