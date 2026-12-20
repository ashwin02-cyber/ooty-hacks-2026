"""
Reproducible Baseline vs Optimised strategy evaluation engine.

Guarantees identical starting conditions across both runs:
- Identical 64x64 grid & environmental layers
- Identical ignition points
- Identical firefighting fleet (positions, capacities, movement ranges)
- Identical simulation parameters & random seed

Honesty rules:
- Reports actual metrics even when the optimised strategy performs worse.
- Returns delta_pct=None when baseline == 0 (never NaN or Infinity).
- Explicitly documents definitions, units, assumptions, and limitations.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.agents.firefighter import FirefighterAgent, UnitStatus
from backend.agents.resource_allocator import ResourceAllocator
from backend.config.settings import DEFAULT_RANDOM_SEED, SIMULATION_INTERVAL_MINUTES
from backend.data.preprocessing import build_demo_environment
from backend.simulation.environment import EnvironmentManager
from backend.simulation.fire_engine import FireEngine, FireState
from backend.simulation.grid_manager import GridManager


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _safe_delta_pct(baseline: Optional[float], optimised: Optional[float]) -> Optional[float]:
    if baseline is None or optimised is None:
        return None
    if baseline == 0:
        return None
    return round(((optimised - baseline) / baseline) * 100.0, 2)


def _default_fleet() -> list[dict[str, Any]]:
    return [
        {"unit_id": "FF-01", "callsign": "Alpha-1", "row": 18, "col": 18, "capacity": 100.0, "movement_range": 6},
        {"unit_id": "FF-02", "callsign": "Bravo-1", "row": 36, "col": 16, "capacity": 100.0, "movement_range": 6},
        {"unit_id": "FF-03", "callsign": "Charlie-1", "row": 28, "col": 44, "capacity": 120.0, "movement_range": 7},
        {"unit_id": "FF-04", "callsign": "Delta-1", "row": 46, "col": 32, "capacity": 100.0, "movement_range": 6},
    ]


def _default_ignitions() -> list[dict[str, int]]:
    return [{"row": 30, "col": 24}]


def _build_zone_weight_map(zones: list[dict[str, Any]]) -> dict[tuple[int, int], float]:
    weights: dict[tuple[int, int], float] = {}
    for z in zones:
        w = float(z.get("priority_weight", 0.5))
        for r in range(int(z["row_start"]), int(z["row_end"]) + 1):
            for c in range(int(z["col_start"]), int(z["col_end"]) + 1):
                prev = weights.get((r, c), 0.0)
                if w > prev:
                    weights[(r, c)] = w
    return weights


def _run_single_strategy(
    *,
    strategy: str,
    scenario_name: str,
    ignitions: list[dict[str, int]],
    fleet_spec: list[dict[str, Any]],
    steps: int,
    seed: int,
    wind_speed: float,
    wind_direction_degrees: float,
    moisture_base: float,
    vegetation_base: float,
    suppression_cost: float = 20.0,
    suppression_strength: float = 0.85,
) -> dict[str, Any]:
    grid = GridManager()
    env = EnvironmentManager()
    env_meta = build_demo_environment(
        grid,
        env,
        scenario_name=scenario_name,
        wind_speed=wind_speed,
        wind_direction_degrees=wind_direction_degrees,
        moisture_base=moisture_base,
        vegetation_base=vegetation_base,
    )
    engine = FireEngine(
        grid,
        env,
        enable_propagation=True,
        seed=seed,
        interval_minutes=SIMULATION_INTERVAL_MINUTES,
    )

    for ig in ignitions:
        r, c = int(ig["row"]), int(ig["col"])
        if grid.is_valid_coordinate(r, c) and grid.get_cell(r, c).state == FireState.UNBURNED.value:
            engine.ignite_cell(r, c)

    agent = FirefighterAgent(grid)
    for spec in fleet_spec:
        agent.register_unit(
            unit_id=spec["unit_id"],
            callsign=spec.get("callsign", spec["unit_id"]),
            row=int(spec["row"]),
            col=int(spec["col"]),
            capacity=float(spec["capacity"]),
            movement_range=int(spec["movement_range"]),
        )

    allocator = ResourceAllocator(agent)
    zone_weights = _build_zone_weight_map(env_meta.get("zones", []))
    units_ever_deployed: set[str] = set()
    active_targets: dict[str, tuple[int, int]] = {}
    ever_threatened: set[tuple[int, int]] = set()
    timeline: list[dict[str, Any]] = []

    for step_idx in range(steps):
        # Record threatened cells before intervention
        risk_grid = engine.estimate_next_step_risk_grid()
        for r in range(grid.rows):
            for c in range(grid.cols):
                if grid.get_cell(r, c).state == FireState.UNBURNED.value and risk_grid[r][c] >= 0.35:
                    ever_threatened.add((r, c))

        # Gather targets
        if strategy == "baseline":
            # Baseline scans burning cells in row-major order without risk ranking
            targets = [
                {"row": r, "col": c, "priority": 0.5, "state": "burning"}
                for r, c in engine.get_active_burning_cells()
            ][:20]
            plan = allocator.allocate_baseline(targets, allow_multi_step=True)
        else:
            targets = engine.get_frontier_targets(max_targets=24)
            plan = allocator.allocate_optimised(
                targets,
                zone_weights=zone_weights,
                spread_bearing_degrees=wind_direction_degrees,
                allow_multi_step=True,
            )

        # Deploy newly allocated units
        for alloc in plan["allocations"]:
            uid = alloc["unit_id"]
            tr, tc = int(alloc["target_row"]), int(alloc["target_col"])
            unit = agent.get_unit(uid)
            if unit.status == UnitStatus.AVAILABLE and unit.remaining_resource > 0:
                agent.deploy_unit(uid)
                active_targets[uid] = (tr, tc)
                units_ever_deployed.add(uid)

        # Move deployed units toward targets (no teleporting) and suppress on arrival
        for unit in agent.get_all_units():
            if unit.status == UnitStatus.DEPLOYED and unit.unit_id in active_targets:
                tr, tc = active_targets[unit.unit_id]
                move_info = agent.step_toward(unit.unit_id, tr, tc, allow_deployed=True)
                if move_info["arrived"] or move_info["remaining_distance"] <= 1:
                    cost = min(suppression_cost, unit.remaining_resource)
                    if cost > 0:
                        agent.consume_resource(unit.unit_id, cost)
                        engine.suppress_cell(tr, tc, strength=suppression_strength)
                        # In optimised strategy, also dampen adjacent unburned downwind cell
                        if strategy == "optimised":
                            for dr, dc in ((0, 1), (1, 0), (-1, 0)):
                                nr, nc = tr + dr, tc + dc
                                if grid.is_valid_coordinate(nr, nc) and grid.get_cell(nr, nc).state == FireState.UNBURNED.value:
                                    engine.suppress_cell(nr, nc, strength=0.35)
                    # Clear assignment & enter cooldown
                    del active_targets[unit.unit_id]
                    agent.start_cooldown(unit.unit_id, steps=1)
            elif unit.status == UnitStatus.REFILLING:
                agent.refill_unit(unit.unit_id)

        # Advance cooldowns and fire step
        agent.advance_cooldowns()
        metrics = engine.advance_step()
        timeline.append({
            "step": metrics["current_step"],
            "elapsed_minutes": metrics["elapsed_minutes"],
            "burning_cells": metrics["total_burning_cells"],
            "burned_area_ha": metrics["total_burned_area_hectares"],
            "suppressed_cells": metrics["suppressed_cells"],
        })

        if metrics["total_burning_cells"] == 0 and metrics["containment_time_minutes"] is not None:
            break

    final_metrics = engine.get_metrics()
    total_resource_consumed = round(
        sum(u.total_resource_consumed for u in agent.get_all_units()), 2
    )
    total_travel_distance = sum(u.total_travel_distance for u in agent.get_all_units())

    protected = sum(
        1 for (r, c) in ever_threatened
        if grid.get_cell(r, c).state == FireState.UNBURNED.value
    )
    total_threatened = len(ever_threatened)
    coverage = round(protected / total_threatened, 4) if total_threatened > 0 else 1.0

    return {
        "strategy": strategy,
        "burned_area_ha": final_metrics["total_burned_area_hectares"],
        "total_burned_cells": final_metrics["total_burned_cells"],
        "remaining_burning_cells": final_metrics["total_burning_cells"],
        "peak_burning_cells": final_metrics["peak_burning_cells"],
        "suppressed_cells": final_metrics["suppressed_cells"],
        "containment_time_min": final_metrics["containment_time_minutes"],
        "contained_within_horizon": final_metrics["containment_time_minutes"] is not None,
        "steps_executed": final_metrics["current_step"],
        "resource_usage": total_resource_consumed,
        "units_deployed": len(units_ever_deployed),
        "total_travel_distance_cells": total_travel_distance,
        "total_threatened_cells": total_threatened,
        "protected_threatened_cells": protected,
        "threatened_coverage": coverage,
        "containment_effectiveness": coverage,
        "timeline": timeline,
    }


def run_baseline_vs_optimised(
    *,
    scenario_name: str = "demo_nilgiris_ridge",
    ignitions: Optional[list[dict[str, int]]] = None,
    fleet_spec: Optional[list[dict[str, Any]]] = None,
    steps: int = 24,
    seed: int = DEFAULT_RANDOM_SEED,
    wind_speed: float = 9.5,
    wind_direction_degrees: float = 80.0,
    moisture_base: float = 0.24,
    vegetation_base: float = 0.78,
) -> dict[str, Any]:
    """Run identical baseline and optimised simulations and compare metrics."""
    ign = ignitions if ignitions else _default_ignitions()
    fleet = fleet_spec if fleet_spec else _default_fleet()

    common_kwargs = dict(
        scenario_name=scenario_name,
        ignitions=ign,
        fleet_spec=fleet,
        steps=max(1, min(144, int(steps))),
        seed=int(seed),
        wind_speed=float(wind_speed),
        wind_direction_degrees=float(wind_direction_degrees),
        moisture_base=float(moisture_base),
        vegetation_base=float(vegetation_base),
    )

    baseline = _run_single_strategy(strategy="baseline", **common_kwargs)
    optimised = _run_single_strategy(strategy="optimised", **common_kwargs)

    comparison = {
        "burned_area_ha": {
            "baseline": baseline["burned_area_ha"],
            "optimised": optimised["burned_area_ha"],
            "delta": round(optimised["burned_area_ha"] - baseline["burned_area_ha"], 4),
            "delta_pct": _safe_delta_pct(baseline["burned_area_ha"], optimised["burned_area_ha"]),
            "better_direction": "lower",
        },
        "containment_time_min": {
            "baseline": baseline["containment_time_min"],
            "optimised": optimised["containment_time_min"],
            "delta": (
                optimised["containment_time_min"] - baseline["containment_time_min"]
                if baseline["containment_time_min"] is not None
                and optimised["containment_time_min"] is not None
                else None
            ),
            "delta_pct": _safe_delta_pct(
                baseline["containment_time_min"], optimised["containment_time_min"]
            ),
            "better_direction": "lower",
        },
        "resource_usage": {
            "baseline": baseline["resource_usage"],
            "optimised": optimised["resource_usage"],
            "delta": round(optimised["resource_usage"] - baseline["resource_usage"], 2),
            "delta_pct": _safe_delta_pct(baseline["resource_usage"], optimised["resource_usage"]),
            "better_direction": "lower",
        },
        "units_deployed": {
            "baseline": baseline["units_deployed"],
            "optimised": optimised["units_deployed"],
            "delta": optimised["units_deployed"] - baseline["units_deployed"],
            "delta_pct": _safe_delta_pct(baseline["units_deployed"], optimised["units_deployed"]),
            "better_direction": "lower",
        },
        "total_travel_distance_cells": {
            "baseline": baseline["total_travel_distance_cells"],
            "optimised": optimised["total_travel_distance_cells"],
            "delta": optimised["total_travel_distance_cells"] - baseline["total_travel_distance_cells"],
            "delta_pct": _safe_delta_pct(
                baseline["total_travel_distance_cells"], optimised["total_travel_distance_cells"]
            ),
            "better_direction": "lower",
        },
        "threatened_coverage": {
            "baseline": baseline["threatened_coverage"],
            "optimised": optimised["threatened_coverage"],
            "delta": round(optimised["threatened_coverage"] - baseline["threatened_coverage"], 4),
            "delta_pct": _safe_delta_pct(
                baseline["threatened_coverage"], optimised["threatened_coverage"]
            ),
            "better_direction": "higher",
        },
    }

    return {
        "evaluation_id": f"EVAL-{uuid.uuid4().hex[:8].upper()}",
        "scenario_name": scenario_name,
        "data_source": "synthetic_demo",
        "is_demo": True,
        "seed": int(seed),
        "steps": common_kwargs["steps"],
        "initial_conditions": {
            "ignitions": ign,
            "fleet_size": len(fleet),
            "wind_speed_ms": common_kwargs["wind_speed"],
            "wind_direction_degrees": common_kwargs["wind_direction_degrees"],
            "moisture_base": common_kwargs["moisture_base"],
            "vegetation_base": common_kwargs["vegetation_base"],
        },
        "baseline": baseline,
        "optimised": optimised,
        "comparison": comparison,
        "methodology_note": (
            "Both runs start from identical 64x64 synthetic terrain, ignitions, fleet "
            "capacities, movement ranges, and random seed. Results are reported strictly "
            "as measured — including cases where either strategy underperforms. "
            "Optimised strategy uses a risk-, zone-, and downwind-weighted heuristic allocator."
        ),
        "created_at": _utc_now(),
    }
