
class ResourceAllocator:

    def __init__(self, firefighter_agent):

        self.firefighter_agent = firefighter_agent

    def allocate_resources(self, targets):

        """
        targets format:

        [
            {
                "row": 10,
                "col": 12,
                "priority": 0.9
            }
        ]

        Priority is supplied by an external prediction
        or decision-making component.
        """

        available_units = list(
            self.firefighter_agent.get_all_units()
        )

        available_units = [
            unit for unit in available_units
            if unit.status.value == "available"
        ]

        # Process higher-priority targets first.
        sorted_targets = sorted(
            targets,
            key=lambda target: target["priority"],
            reverse=True
        )

        allocations = []
        assigned_units = set()

        for target in sorted_targets:

            best_unit = None
            best_distance = float("inf")

            for unit in available_units:

                if unit.unit_id in assigned_units:
                    continue

                distance = (
                    abs(unit.row - target["row"])
                    + abs(unit.col - target["col"])
                )

                if distance > unit.movement_range:
                    continue

                if distance < best_distance:
                    best_distance = distance
                    best_unit = unit

            if best_unit is None:
                continue

            allocations.append({
                "unit_id": best_unit.unit_id,
                "target_row": target["row"],
                "target_col": target["col"],
                "priority": target["priority"],
                "distance": best_distance
            })

            assigned_units.add(best_unit.unit_id)

        return {
            "total_targets": len(targets),
            "allocated_targets": len(allocations),
            "unallocated_targets": (
                len(targets) - len(allocations)
            ),
            "allocations": allocations
        }
