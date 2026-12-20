"""
Firefighting resource allocation engine.

Provides:
- allocate_resources(targets): backward-compatible priority-sorted nearest-unit
  allocation strictly within single-step movement_range.
- allocate_baseline(targets): simple nearest-available-unit strategy without
  risk/priority weighting (for Baseline vs Optimised comparison).
- allocate_optimised(targets, ...): risk-, priority-, zone-importance-, and
  resource-capacity-aware heuristic allocator with full assignment explanations.

Honesty note:
The optimised allocator is a multi-factor heuristic greedy matcher, NOT a
mathematically proven global optimum.
"""

from __future__ import annotations

import math
from typing import Any, Optional


def _manhattan(r1: int, c1: int, r2: int, c2: int) -> int:
    return abs(r1 - r2) + abs(c1 - c2)


def _direction_alignment_bonus(
    target_row: int,
    target_col: int,
    centroid_row: float,
    centroid_col: float,
    spread_bearing_deg: Optional[float],
) -> float:
    """Return 0.0..0.25 bonus for targets located downwind of active fire centroid."""
    if spread_bearing_deg is None:
        return 0.0
    dr = target_row - centroid_row
    dc = target_col - centroid_col
    dist = math.hypot(dr, dc)
    if dist < 1e-6:
        return 0.0
    rad = math.radians(spread_bearing_deg % 360.0)
    wind_r = -math.cos(rad)
    wind_c = math.sin(rad)
    cos_align = (dr / dist) * wind_r + (dc / dist) * wind_c
    return max(0.0, cos_align) * 0.25


class ResourceAllocator:

    def __init__(self, firefighter_agent):

        self.firefighter_agent = firefighter_agent

    def allocate_resources(self, targets):
        """
        Backward-compatible priority-sorted nearest-unit allocation.

        targets format:
        [{"row": 10, "col": 12, "priority": 0.9}]
        """

        available_units = [
            unit for unit in self.firefighter_agent.get_all_units()
            if unit.status.value == "available"
        ]

        # Process higher-priority targets first.
        sorted_targets = sorted(
            targets,
            key=lambda target: target["priority"],
            reverse=True
        )

        allocations = []
        unallocated_detail = []
        assigned_units = set()

        for target in sorted_targets:

            best_unit = None
            best_distance = float("inf")

            for unit in available_units:

                if unit.unit_id in assigned_units:
                    continue

                distance = _manhattan(
                    unit.row, unit.col, target["row"], target["col"]
                )

                if distance > unit.movement_range:
                    continue

                if distance < best_distance:
                    best_distance = distance
                    best_unit = unit

            if best_unit is None:
                unallocated_detail.append({
                    "target_row": target["row"],
                    "target_col": target["col"],
                    "priority": target["priority"],
                    "reason": "no_available_unit_within_movement_range",
                })
                continue

            allocations.append({
                "unit_id": best_unit.unit_id,
                "target_row": target["row"],
                "target_col": target["col"],
                "priority": target["priority"],
                "distance": best_distance,
                "reason": "highest_priority_nearest_reachable_unit",
            })

            assigned_units.add(best_unit.unit_id)

        remaining_capacity = round(
            sum(
                u.remaining_resource
                for u in available_units
                if u.unit_id not in assigned_units
            ),
            2,
        )

        return {
            "strategy": "priority_nearest_within_range",
            "total_targets": len(targets),
            "allocated_targets": len(allocations),
            "unallocated_targets": len(targets) - len(allocations),
            "unallocated_targets_detail": unallocated_detail,
            "remaining_available_capacity": remaining_capacity,
            "allocations": allocations,
        }

    def allocate_baseline(
        self,
        targets: list[dict[str, Any]],
        *,
        allow_multi_step: bool = True,
    ) -> dict[str, Any]:
        """
        Baseline dispatch strategy: ignores risk priority, zone weights, and
        predicted spread direction. Assigns targets in listed order to the
        nearest available unit with any remaining resource.
        """
        available_units = [
            u for u in self.firefighter_agent.get_all_units()
            if u.status.value == "available" and u.remaining_resource > 0
        ]

        allocations: list[dict[str, Any]] = []
        unallocated_detail: list[dict[str, Any]] = []
        assigned_units: set[str] = set()

        for target in targets:
            t_row, t_col = int(target["row"]), int(target["col"])
            best_unit = None
            best_dist = float("inf")

            for unit in available_units:
                if unit.unit_id in assigned_units:
                    continue
                dist = _manhattan(unit.row, unit.col, t_row, t_col)
                if not allow_multi_step and dist > unit.movement_range:
                    continue
                if dist < best_dist:
                    best_dist = dist
                    best_unit = unit

            if best_unit is None:
                unallocated_detail.append({
                    "target_row": t_row,
                    "target_col": t_col,
                    "priority": target.get("priority", 0.0),
                    "reason": "no_available_unit_with_resources",
                })
                continue

            assigned_units.add(best_unit.unit_id)
            allocations.append({
                "unit_id": best_unit.unit_id,
                "target_row": t_row,
                "target_col": t_col,
                "priority": round(float(target.get("priority", 0.0)), 4),
                "distance": int(best_dist),
                "steps_to_arrive": (
                    max(1, math.ceil(best_dist / max(1, best_unit.movement_range)))
                    if best_dist > 0
                    else 0
                ),
                "remaining_resource": round(float(best_unit.remaining_resource), 2),
                "reason": "baseline_nearest_available_no_risk_weighting",
            })

        return {
            "strategy": "baseline_nearest_available",
            "is_globally_optimal": False,
            "total_targets": len(targets),
            "allocated_targets": len(allocations),
            "unallocated_targets": len(unallocated_detail),
            "unallocated_targets_detail": unallocated_detail,
            "allocations": allocations,
        }

    def allocate_optimised(
        self,
        targets: list[dict[str, Any]],
        *,
        zone_weights: Optional[dict[tuple[int, int], float]] = None,
        spread_bearing_degrees: Optional[float] = None,
        allow_multi_step: bool = True,
    ) -> dict[str, Any]:
        """
        Risk- and capacity-aware heuristic allocation strategy.
        Considers:
        - Predicted/current fire risk priority
        - Threatened region/zone importance weight
        - Downwind spread direction alignment
        - Distance & movement range (travel steps required)
        - Unit remaining resource fraction
        """
        available_units = [
            u for u in self.firefighter_agent.get_all_units()
            if u.status.value == "available" and u.remaining_resource > 0
        ]

        if not targets:
            return {
                "strategy": "risk_weighted_heuristic_allocator",
                "is_globally_optimal": False,
                "note": "Heuristic multi-factor matcher (not mathematically globally optimal).",
                "total_targets": 0,
                "allocated_targets": 0,
                "unallocated_targets": 0,
                "unallocated_targets_detail": [],
                "allocations": [],
            }

        centroid_r = sum(float(t["row"]) for t in targets) / len(targets)
        centroid_c = sum(float(t["col"]) for t in targets) / len(targets)

        # Score targets by combined risk, zone weight, and downwind spread alignment
        enriched_targets: list[dict[str, Any]] = []
        for target in targets:
            r, c = int(target["row"]), int(target["col"])
            base_prio = float(target.get("priority", 0.5))
            risk = float(target.get("risk_score", base_prio))
            z_weight = float(
                zone_weights.get((r, c), target.get("zone_weight", 0.5))
                if zone_weights
                else target.get("zone_weight", 0.5)
            )
            downwind_bonus = _direction_alignment_bonus(
                r, c, centroid_r, centroid_c, spread_bearing_degrees
            )
            effective_priority = round(
                0.50 * max(base_prio, risk) + 0.30 * z_weight + downwind_bonus,
                4,
            )
            enriched_targets.append({
                **target,
                "row": r,
                "col": c,
                "effective_priority": effective_priority,
                "zone_weight": round(z_weight, 3),
                "downwind_bonus": round(downwind_bonus, 3),
            })

        enriched_targets.sort(key=lambda t: t["effective_priority"], reverse=True)

        allocations: list[dict[str, Any]] = []
        unallocated_detail: list[dict[str, Any]] = []
        assigned_units: set[str] = set()

        for target in enriched_targets:
            t_row, t_col = target["row"], target["col"]
            best_unit = None
            best_score = -1.0
            best_dist = 0

            for unit in available_units:
                if unit.unit_id in assigned_units:
                    continue
                dist = _manhattan(unit.row, unit.col, t_row, t_col)
                if not allow_multi_step and dist > unit.movement_range:
                    continue

                resource_ratio = unit.remaining_resource / max(1e-6, unit.capacity)
                proximity_score = 1.0 / (1.0 + dist / max(1.0, float(unit.movement_range)))
                # Prefer closer, better-supplied units for highest-risk targets
                match_score = (
                    0.55 * target["effective_priority"]
                    + 0.30 * proximity_score
                    + 0.15 * resource_ratio
                )
                if match_score > best_score:
                    best_score = match_score
                    best_unit = unit
                    best_dist = dist

            if best_unit is None:
                unallocated_detail.append({
                    "target_row": t_row,
                    "target_col": t_col,
                    "priority": target["effective_priority"],
                    "reason": (
                        "no_available_unit_within_movement_range"
                        if not allow_multi_step
                        else "no_available_unit_with_resources"
                    ),
                })
                continue

            assigned_units.add(best_unit.unit_id)
            reasons = [
                f"effective_priority={target['effective_priority']:.2f}",
                f"distance={best_dist} cells",
                f"resource={best_unit.remaining_resource:.0f}/{best_unit.capacity:.0f}",
            ]
            if target["downwind_bonus"] > 0.05:
                reasons.append(f"downwind_bonus=+{target['downwind_bonus']:.2f}")
            if target["zone_weight"] > 0.65:
                reasons.append(f"high_value_zone={target['zone_weight']:.2f}")

            allocations.append({
                "unit_id": best_unit.unit_id,
                "target_row": t_row,
                "target_col": t_col,
                "priority": target["effective_priority"],
                "base_priority": round(float(target.get("priority", 0.0)), 4),
                "distance": int(best_dist),
                "steps_to_arrive": (
                    max(1, math.ceil(best_dist / max(1, best_unit.movement_range)))
                    if best_dist > 0
                    else 0
                ),
                "remaining_resource": round(float(best_unit.remaining_resource), 2),
                "match_score": round(best_score, 4),
                "reason": "; ".join(reasons),
            })

        total_cap = sum(u.capacity for u in self.firefighter_agent.get_all_units())
        rem_cap = sum(u.remaining_resource for u in self.firefighter_agent.get_all_units())
        unassigned_avail = sum(
            u.remaining_resource
            for u in available_units
            if u.unit_id not in assigned_units
        )

        return {
            "strategy": "risk_weighted_heuristic_allocator",
            "is_globally_optimal": False,
            "note": (
                "Heuristic multi-factor risk-weighted greedy matcher considering risk priority, "
                "zone importance, downwind spread bias, travel distance, and remaining capacity. "
                "Not claimed to be mathematically globally optimal."
            ),
            "total_targets": len(targets),
            "allocated_targets": len(allocations),
            "unallocated_targets": len(unallocated_detail),
            "unallocated_targets_detail": unallocated_detail,
            "resource_usage_summary": {
                "total_fleet_capacity": round(total_cap, 2),
                "remaining_fleet_resource": round(rem_cap, 2),
                "remaining_unassigned_available_resource": round(unassigned_avail, 2),
                "units_allocated": len(allocations),
                "units_available_before": len(available_units),
            },
            "allocations": allocations,
        }
