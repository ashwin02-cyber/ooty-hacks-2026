
import unittest

from backend.simulation.grid_manager import GridManager
from backend.agents.firefighter import (
    FirefighterAgent,
    UnitStatus
)


class TestFirefighterAgent(unittest.TestCase):

    def setUp(self):

        self.grid = GridManager()
        self.agent = FirefighterAgent(self.grid)

        self.unit = self.agent.register_unit(
            unit_id="FF-001",
            row=10,
            col=10,
            capacity=100,
            movement_range=5
        )

    def test_register_unit(self):

        self.assertEqual(self.unit.unit_id, "FF-001")
        self.assertEqual(self.unit.remaining_resource, 100)

    def test_duplicate_registration(self):

        with self.assertRaises(ValueError):
            self.agent.register_unit(
                "FF-001", 5, 5, 100, 5
            )

    def test_move_unit(self):

        self.agent.move_unit("FF-001", 12, 12)

        self.assertEqual(self.unit.row, 12)
        self.assertEqual(self.unit.col, 12)

    def test_movement_limit(self):

        with self.assertRaises(ValueError):
            self.agent.move_unit("FF-001", 20, 20)

    def test_deployment(self):

        self.agent.deploy_unit("FF-001")

        self.assertEqual(
            self.unit.status,
            UnitStatus.DEPLOYED
        )

    def test_resource_consumption(self):

        self.agent.deploy_unit("FF-001")
        self.agent.consume_resource("FF-001", 25)

        self.assertEqual(self.unit.remaining_resource, 75)

    def test_cooldown(self):

        self.agent.deploy_unit("FF-001")
        self.agent.start_cooldown("FF-001", 2)

        self.agent.advance_cooldowns()

        self.assertEqual(self.unit.cooldown_remaining, 1)

        self.agent.advance_cooldowns()

        self.assertEqual(self.unit.status, UnitStatus.AVAILABLE)

    def test_refill(self):

        self.agent.deploy_unit("FF-001")
        self.agent.consume_resource("FF-001", 100)
        self.agent.start_cooldown("FF-001", 1)

        self.agent.advance_cooldowns()

        self.assertEqual(self.unit.status, UnitStatus.REFILLING)

        self.agent.refill_unit("FF-001")

        self.assertEqual(self.unit.remaining_resource, 100)
        self.assertEqual(self.unit.status, UnitStatus.AVAILABLE)


if __name__ == "__main__":
    unittest.main()
