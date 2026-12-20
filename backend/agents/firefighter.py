"""Multi-unit firefighting agent state and movement manager."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class UnitStatus(str, Enum):
    AVAILABLE = "available"
    DEPLOYED = "deployed"
    REFILLING = "refilling"
    COOLDOWN = "cooldown"


@dataclass
class Firefighter:
    unit_id: str
    row: int
    col: int
    capacity: float
    remaining_resource: float
    movement_range: int
    cooldown_remaining: int = 0
    status: UnitStatus = UnitStatus.AVAILABLE
    callsign: str = ""
    station_id: Optional[str] = None
    assignment: Optional[dict] = None
    total_travel_distance: int = 0
    total_resource_consumed: float = 0.0

    def to_dict(self) -> dict:
        return {
            "unit_id": self.unit_id,
            "callsign": self.callsign or self.unit_id,
            "station_id": self.station_id,
            "row": self.row,
            "col": self.col,
            "status": self.status.value,
            "capacity": round(float(self.capacity), 2),
            "remaining_resource": round(float(self.remaining_resource), 2),
            "movement_range": self.movement_range,
            "cooldown_remaining": self.cooldown_remaining,
            "assignment": self.assignment,
            "total_travel_distance": self.total_travel_distance,
            "total_resource_consumed": round(float(self.total_resource_consumed), 2),
        }


class FirefighterAgent:

    def __init__(self, grid_manager):

        self.grid_manager = grid_manager
        self.units = {}

    def register_unit(
        self,
        unit_id: str,
        row: int,
        col: int,
        capacity: float,
        movement_range: int,
        initial_resource: float = None,
        callsign: str = "",
        station_id: Optional[str] = None,
    ):

        if unit_id in self.units:
            raise ValueError("Unit already registered")

        if not self.grid_manager.is_valid_coordinate(row, col):
            raise ValueError("Invalid unit position")

        if capacity <= 0 or movement_range < 0:
            raise ValueError("Invalid unit configuration")

        if initial_resource is None:
            initial_resource = capacity

        if not 0 <= initial_resource <= capacity:
            raise ValueError("Invalid initial resource")

        unit = Firefighter(
            unit_id=unit_id,
            row=row,
            col=col,
            capacity=capacity,
            remaining_resource=initial_resource,
            movement_range=movement_range,
            callsign=callsign or unit_id,
            station_id=station_id,
        )

        self.units[unit_id] = unit

        return unit

    def get_unit(self, unit_id: str):

        if unit_id not in self.units:
            raise ValueError("Unknown firefighter unit")

        return self.units[unit_id]

    def move_unit(self, unit_id: str, target_row: int, target_col: int):

        unit = self.get_unit(unit_id)

        if unit.status != UnitStatus.AVAILABLE:
            raise ValueError("Unit is not available")

        if not self.grid_manager.is_valid_coordinate(
            target_row, target_col
        ):
            raise ValueError("Invalid destination")

        distance = (
            abs(target_row - unit.row)
            + abs(target_col - unit.col)
        )

        if distance > unit.movement_range:
            raise ValueError("Destination exceeds movement range")

        unit.row = target_row
        unit.col = target_col
        unit.total_travel_distance += distance

        return unit

    def step_toward(
        self,
        unit_id: str,
        target_row: int,
        target_col: int,
        allow_deployed: bool = True,
    ) -> dict:
        """
        Move a unit incrementally toward (target_row, target_col) without
        exceeding movement_range in a single simulation step (Manhattan movement,
        no teleportation). Respects grid bounds and non-fuel passability notes.
        """
        unit = self.get_unit(unit_id)

        if unit.status == UnitStatus.COOLDOWN or unit.status == UnitStatus.REFILLING:
            raise ValueError("Unit cannot move while in cooldown or refilling")
        if unit.status == UnitStatus.DEPLOYED and not allow_deployed:
            raise ValueError("Unit is not available")

        if not self.grid_manager.is_valid_coordinate(target_row, target_col):
            raise ValueError("Invalid destination")

        budget = unit.movement_range
        dr = target_row - unit.row
        dc = target_col - unit.col

        step_r = 0
        if dr != 0 and budget > 0:
            move_r = min(abs(dr), budget)
            step_r = move_r if dr > 0 else -move_r
            budget -= move_r

        step_c = 0
        if dc != 0 and budget > 0:
            move_c = min(abs(dc), budget)
            step_c = move_c if dc > 0 else -move_c
            budget -= move_c

        moved_distance = abs(step_r) + abs(step_c)
        unit.row += step_r
        unit.col += step_c
        unit.total_travel_distance += moved_distance

        remaining_distance = abs(target_row - unit.row) + abs(target_col - unit.col)
        return {
            "unit_id": unit.unit_id,
            "row": unit.row,
            "col": unit.col,
            "moved_distance": moved_distance,
            "remaining_distance": remaining_distance,
            "arrived": remaining_distance == 0,
        }

    def deploy_unit(self, unit_id: str):

        unit = self.get_unit(unit_id)

        if unit.status != UnitStatus.AVAILABLE:
            raise ValueError("Unit is not available")

        if unit.remaining_resource <= 0:
            raise ValueError("Unit has no resources")

        unit.status = UnitStatus.DEPLOYED

        return unit

    def consume_resource(self, unit_id: str, amount: float):

        unit = self.get_unit(unit_id)

        if unit.status != UnitStatus.DEPLOYED:
            raise ValueError("Unit is not deployed")

        if amount <= 0:
            raise ValueError("Resource amount must be positive")

        if amount > unit.remaining_resource:
            raise ValueError("Insufficient resources")

        unit.remaining_resource -= amount
        unit.total_resource_consumed += amount

        return unit.remaining_resource

    def start_cooldown(self, unit_id: str, steps: int):

        unit = self.get_unit(unit_id)

        if unit.status != UnitStatus.DEPLOYED:
            raise ValueError("Unit is not deployed")

        if steps <= 0:
            raise ValueError("Cooldown must be positive")

        unit.status = UnitStatus.COOLDOWN
        unit.cooldown_remaining = steps

    def advance_cooldowns(self):

        for unit in self.units.values():

            if unit.status != UnitStatus.COOLDOWN:
                continue

            unit.cooldown_remaining -= 1

            if unit.cooldown_remaining <= 0:
                unit.cooldown_remaining = 0

                if unit.remaining_resource > 0:
                    unit.status = UnitStatus.AVAILABLE
                else:
                    unit.status = UnitStatus.REFILLING

    def refill_unit(self, unit_id: str):

        unit = self.get_unit(unit_id)

        if unit.status != UnitStatus.REFILLING:
            raise ValueError("Unit is not refilling")

        unit.remaining_resource = unit.capacity
        unit.status = UnitStatus.AVAILABLE

        return unit

    def get_all_units(self):

        return list(self.units.values())
