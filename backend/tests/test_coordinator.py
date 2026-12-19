
import unittest

from backend.simulation.grid_manager import GridManager
from backend.agents.firefighter import FirefighterAgent
from backend.agents.coordinator import AgentCoordinator


class TestAgentCoordinator(unittest.TestCase):

    def setUp(self):

        self.grid = GridManager()
        self.agent = FirefighterAgent(self.grid)

        self.agent.register_unit(
            "FF-001", 10, 10, 100, 10
        )

        self.agent.register_unit(
            "FF-002", 20, 20, 100, 10
        )

        self.coordinator = AgentCoordinator(self.agent)

    def test_assign_unit(self):

        assignment = self.coordinator.assign_unit(
            "FF-001", 12, 12
        )

        self.assertEqual(
            assignment["status"],
            "assigned"
        )

    def test_prevent_duplicate_assignment(self):

        self.coordinator.assign_unit(
            "FF-001", 12, 12
        )

        with self.assertRaises(ValueError):
            self.coordinator.assign_unit(
                "FF-001", 13, 13
            )

    def test_available_units(self):

        self.coordinator.assign_unit(
            "FF-001", 12, 12
        )

        available = self.coordinator.get_available_units()

        self.assertEqual(len(available), 1)
        self.assertEqual(available[0].unit_id, "FF-002")

    def test_complete_assignment(self):

        self.coordinator.assign_unit(
            "FF-001", 12, 12
        )

        self.coordinator.complete_assignment("FF-001")

        self.assertEqual(
            len(self.coordinator.get_active_assignments()),
            0
        )

    def test_team_status(self):

        self.coordinator.assign_unit(
            "FF-001", 12, 12
        )

        status = self.coordinator.get_team_status()

        self.assertEqual(status["total_units"], 2)
        self.assertEqual(status["deployed_units"], 1)
        self.assertEqual(status["available_units"], 1)


if __name__ == "__main__":
    unittest.main()
