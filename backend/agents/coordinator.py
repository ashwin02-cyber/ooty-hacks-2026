
from backend.agents.firefighter import (
    FirefighterAgent,
    UnitStatus
)


class AgentCoordinator:

    def __init__(self, firefighter_agent: FirefighterAgent):

        self.firefighter_agent = firefighter_agent
        self.assignments = {}

    def assign_unit(self, unit_id: str, target_row: int, target_col: int):

        unit = self.firefighter_agent.get_unit(unit_id)

        if unit.status != UnitStatus.AVAILABLE:
            raise ValueError("Unit is not available")

        if unit_id in self.assignments:
            raise ValueError("Unit already has an assignment")

        # Move unit towards the requested target.
        self.firefighter_agent.move_unit(
            unit_id,
            target_row,
            target_col
        )

        self.firefighter_agent.deploy_unit(unit_id)

        self.assignments[unit_id] = {
            "target_row": target_row,
            "target_col": target_col,
            "status": "assigned"
        }

        return self.assignments[unit_id]

    def complete_assignment(self, unit_id: str):

        if unit_id not in self.assignments:
            raise ValueError("Unit has no active assignment")

        unit = self.firefighter_agent.get_unit(unit_id)

        if unit.status != UnitStatus.DEPLOYED:
            raise ValueError("Unit is not deployed")

        self.assignments[unit_id]["status"] = "completed"

        del self.assignments[unit_id]

        unit.status = UnitStatus.AVAILABLE

    def get_active_assignments(self):

        return self.assignments.copy()

    def get_available_units(self):

        return [
            unit
            for unit in self.firefighter_agent.get_all_units()
            if unit.status == UnitStatus.AVAILABLE
        ]

    def advance_cooldowns(self):

        self.firefighter_agent.advance_cooldowns()

    def get_team_status(self):

        units = self.firefighter_agent.get_all_units()

        return {
            "total_units": len(units),
            "available_units": sum(
                unit.status == UnitStatus.AVAILABLE
                for unit in units
            ),
            "deployed_units": sum(
                unit.status == UnitStatus.DEPLOYED
                for unit in units
            ),
            "refilling_units": sum(
                unit.status == UnitStatus.REFILLING
                for unit in units
            ),
            "cooldown_units": sum(
                unit.status == UnitStatus.COOLDOWN
                for unit in units
            )
        }
