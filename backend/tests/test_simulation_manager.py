
import unittest

from backend.simulation.simulation_manager import SimulationManager


class TestSimulationManager(unittest.TestCase):

    def setUp(self):
        self.manager = SimulationManager()
        self.state = self.manager.create_simulation("SIM-001")

    def test_create_simulation(self):
        self.assertEqual(self.state.simulation_id, "SIM-001")
        self.assertEqual(self.state.current_step, 0)

    def test_start_simulation(self):
        state = self.manager.start_simulation("SIM-001")
        self.assertTrue(state.is_running)

    def test_advance_simulation(self):
        self.manager.start_simulation("SIM-001")
        state = self.manager.advance_simulation("SIM-001")

        self.assertEqual(state.current_step, 1)
        self.assertEqual(state.elapsed_minutes, 10)

    def test_pause_simulation(self):
        self.manager.start_simulation("SIM-001")
        state = self.manager.pause_simulation("SIM-001")

        self.assertFalse(state.is_running)

    def test_duplicate_simulation(self):
        with self.assertRaises(ValueError):
            self.manager.create_simulation("SIM-001")

    def test_unknown_simulation(self):
        with self.assertRaises(ValueError):
            self.manager.start_simulation("SIM-999")


if __name__ == "__main__":
    unittest.main()
