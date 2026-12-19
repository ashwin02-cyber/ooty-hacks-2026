
import unittest

from backend.simulation.grid_manager import GridManager
from backend.agents.firefighter import FirefighterAgent
from backend.agents.resource_allocator import ResourceAllocator


class TestResourceAllocator(unittest.TestCase):

    def setUp(self):

        self.grid = GridManager()
        self.agent = FirefighterAgent(self.grid)

        self.agent.register_unit(
            "FF-001", 10, 10, 100, 10
        )

        self.agent.register_unit(
            "FF-002", 30, 30, 100, 10
        )

        self.allocator = ResourceAllocator(self.agent)

    def test_allocate_single_target(self):

        result = self.allocator.allocate_resources([
            {"row": 12, "col": 12, "priority": 0.9}
        ])

        self.assertEqual(result["allocated_targets"], 1)

    def test_allocate_multiple_targets(self):

        result = self.allocator.allocate_resources([
            {"row": 12, "col": 12, "priority": 0.9},
            {"row": 28, "col": 28, "priority": 0.8}
        ])

        self.assertEqual(result["allocated_targets"], 2)

    def test_higher_priority_processed_first(self):

        result = self.allocator.allocate_resources([
            {"row": 12, "col": 12, "priority": 0.5},
            {"row": 28, "col": 28, "priority": 0.9}
        ])

        self.assertEqual(
            result["allocations"][0]["priority"],
            0.9
        )

    def test_prevent_duplicate_unit_assignment(self):

        result = self.allocator.allocate_resources([
            {"row": 12, "col": 12, "priority": 0.9},
            {"row": 13, "col": 13, "priority": 0.8}
        ])

        assigned = [
            item["unit_id"]
            for item in result["allocations"]
        ]

        self.assertEqual(len(assigned), len(set(assigned)))

    def test_unreachable_target(self):

        result = self.allocator.allocate_resources([
            {"row": 60, "col": 60, "priority": 0.9}
        ])

        self.assertEqual(result["allocated_targets"], 0)
        self.assertEqual(result["unallocated_targets"], 1)

    def test_no_available_units(self):

        self.agent.deploy_unit("FF-001")
        self.agent.deploy_unit("FF-002")

        result = self.allocator.allocate_resources([
            {"row": 12, "col": 12, "priority": 0.9}
        ])

        self.assertEqual(result["allocated_targets"], 0)


if __name__ == "__main__":
    unittest.main()
