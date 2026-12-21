"""
Multi-simulation isolated orchestrator for The Fireline platform.

Single source of truth coordinating:
- Isolated 64x64 GridManager, EnvironmentManager, FireEngine per simulation_id
- Multi-agent FirefighterAgent, AgentCoordinator, ResourceAllocator
- Standalone AI/ML service via AIServiceClient (graceful offline degradation)
- Innovation Feature 1: AlertDispatchManager
- Innovation Feature 2: RegionalImpactEngine
- SQLite persistence via FirelineDatabase
"""

from __future__ import annotations
import math


from datetime import datetime, timezone
from typing import Any, Optional

from backend.agents.coordinator import AgentCoordinator
from backend.agents.firefighter import FirefighterAgent, UnitStatus
from backend.agents.resource_allocator import ResourceAllocator
from backend.config.settings import (
    CELL_SIZE_METERS,
    DEFAULT_RANDOM_SEED,
    GRID_SIZE,
    MAX_SIMULATION_STEPS,
    IMPACT_PREDICTED_PROB_THRESHOLD,
    SIMULATION_INTERVAL_MINUTES,
)
from backend.data.preprocessing import build_demo_environment
from backend.db.fireline_db import FirelineDatabase
from backend.services.ai_client import AIServiceClient
from backend.services.alert_dispatch import AlertDispatchManager
from backend.services.evaluation import run_baseline_vs_optimised
from backend.services.regional_impact import RegionalImpactEngine
from backend.simulation.environment import EnvironmentManager
from backend.simulation.fire_engine import FireEngine, FireState
from backend.simulation.grid_manager import GridManager
from concurrent.futures import ThreadPoolExecutor, as_completed


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _default_demo_stations() -> list[dict[str, Any]]:
    return [
        {
            "station_id": "STN-NORTH",
            "station_name": "North Ridge Fire Station (Demo)",
            "row": 12,
            "col": 18,
            "total_personnel": 6,
            "available_personnel": 4,
            "station_status": "operational",
            "is_demo": True,
        },
        {
            "station_id": "STN-WEST",
            "station_name": "West Valley Response Post (Demo)",
            "row": 36,
            "col": 10,
            "total_personnel": 8,
            "available_personnel": 6,
            "station_status": "operational",
            "is_demo": True,
        },
        {
            "station_id": "STN-EAST",
            "station_name": "East Slope Sub-Station (Demo)",
            "row": 28,
            "col": 52,
            "total_personnel": 10,
            "available_personnel": 8,
            "station_status": "operational",
            "is_demo": True,
        },
        {
            "station_id": "STN-SOUTH",
            "station_name": "South Basin Reserve Station (Demo)",
            "row": 52,
            "col": 34,
            "total_personnel": 8,
            "available_personnel": 7,
            "station_status": "operational",
            "is_demo": True,
        },
    ]


def _default_demo_units() -> list[dict[str, Any]]:
    return [
        {"unit_id": "FF-01", "callsign": "Alpha-1", "station_id": "STN-NORTH", "row": 16, "col": 20, "capacity": 100.0, "movement_range": 6},
        {"unit_id": "FF-02", "callsign": "Bravo-1", "station_id": "STN-WEST", "row": 34, "col": 14, "capacity": 100.0, "movement_range": 6},
        {"unit_id": "FF-03", "callsign": "Charlie-1", "station_id": "STN-EAST", "row": 28, "col": 44, "capacity": 120.0, "movement_range": 7},
        {"unit_id": "FF-04", "callsign": "Delta-1", "station_id": "STN-SOUTH", "row": 46, "col": 32, "capacity": 100.0, "movement_range": 6},
    ]


class SimulationSession:
    """Self-contained state for a single isolated simulation_id."""

    def __init__(
        self,
        simulation_id: str,
        *,
        seed: int = DEFAULT_RANDOM_SEED,
        scenario_name: str = "demo_nilgiris_ridge",
        wind_speed: float = 9.5,
        wind_direction_degrees: float = 80.0,
        moisture_base: float = 0.24,
        vegetation_base: float = 0.78,
        initial_ignition: Optional[tuple[int, int]] = (30, 24),
        load_demo_assets: bool = True,
    ):
        self.simulation_id = simulation_id
        self.seed = int(seed)
        self.scenario_name = scenario_name
        self.wind_speed = float(wind_speed)
        self.wind_direction_degrees = float(wind_direction_degrees)
        self.moisture_base = float(moisture_base)
        self.vegetation_base = float(vegetation_base)
        self.initial_ignition = initial_ignition
        self.load_demo_assets = load_demo_assets
        self.created_at = _utc_now()

        self.is_running = False
        self.is_completed = False
        self.status = "created"
        self.latest_ai_result: Optional[dict[str, Any]] = None
        self.latest_ai_exposure: dict[str, dict[str, Any]] = {}
        self.latest_ai_impact: Optional[dict[str, Any]] = None
        self.ai_assessment_status: dict[str, Any] = {
            "exposure": "not_run",
            "impact": "not_run",
        }

        self._init_components()

    def _init_components(self) -> None:
        self.grid_manager = GridManager()
        self.env_manager = EnvironmentManager()
        self.env_metadata = build_demo_environment(
            self.grid_manager,
            self.env_manager,
            scenario_name=self.scenario_name,
            wind_speed=self.wind_speed,
            wind_direction_degrees=self.wind_direction_degrees,
            moisture_base=self.moisture_base,
            vegetation_base=self.vegetation_base,
        )
        self.fire_engine = FireEngine(
            self.grid_manager,
            self.env_manager,
            enable_propagation=True,
            seed=self.seed,
            interval_minutes=SIMULATION_INTERVAL_MINUTES,
        )
        self.firefighter_agent = FirefighterAgent(self.grid_manager)
        self.coordinator = AgentCoordinator(self.firefighter_agent)
        self.allocator = ResourceAllocator(self.firefighter_agent)
        self.alert_dispatch = AlertDispatchManager(
            self.simulation_id,
            self.firefighter_agent,
            self.fire_engine,
        )
        self.impact_engine = RegionalImpactEngine(
            self.simulation_id,
            self.fire_engine,
            zones=self.env_metadata.get("zones", []) if self.load_demo_assets else [],
        )
        self.active_targets: dict[str, tuple[int, int]] = {}
        self.zone_weights: dict[tuple[int, int], float] = {}

        if self.load_demo_assets:
            for st in _default_demo_stations():
                self.alert_dispatch.register_station(**st)
            for u in _default_demo_units():
                self.firefighter_agent.register_unit(**u)
            for z in self.env_metadata.get("zones", []):
                w = float(z.get("priority_weight", 0.5))
                for r in range(int(z["row_start"]), int(z["row_end"]) + 1):
                    for c in range(int(z["col_start"]), int(z["col_end"]) + 1):
                        if w > self.zone_weights.get((r, c), 0.0):
                            self.zone_weights[(r, c)] = w

        if self.initial_ignition is not None:
            r, c = self.initial_ignition
            if (
                self.grid_manager.is_valid_coordinate(r, c)
                and self.grid_manager.get_cell(r, c).state == FireState.UNBURNED.value
            ):
                self.fire_engine.ignite_cell(r, c)

    def reset(self) -> None:
        self.is_running = False
        self.is_completed = False
        self.status = "created"
        self.latest_ai_result = None
        self.latest_ai_exposure = {}
        self.latest_ai_impact = None
        self.ai_assessment_status = {
            "exposure": "not_run",
            "impact": "not_run",
        }
        self._init_components()

    def build_ai_cells_payload(self) -> list[dict[str, Any]]:
        cells: list[dict[str, Any]] = []
        for r in range(self.grid_manager.rows):
            for c in range(self.grid_manager.cols):
                gc = self.grid_manager.get_cell(r, c)
                ec = self.env_manager.get_cell(r, c)
                cells.append({
                    "row": r,
                    "col": c,
                    "fire_state": gc.state,
                    "elevation_m": ec.elevation_m,
                    "slope_degrees": ec.slope_degrees,
                    "vegetation_density": ec.vegetation_density,
                    "moisture": ec.moisture,
                    "wind_speed": ec.wind_speed,
                    "wind_direction_degrees": ec.wind_direction_degrees,
                })
        return cells


    def build_ai_fire_grid(self) -> list[list[int]]:
        """
        Convert backend FireState values into the AI service's
        required representation:
        0 = unburned, 1 = burning, 2 = burned.

        NON_FUEL is represented as 0 because the AI contract
        does not currently support a separate non-fuel value.
        """
        state_mapping = {
            FireState.UNBURNED.value: 0,
            FireState.BURNING.value: 1,
            FireState.BURNED.value: 2,
            FireState.NON_FUEL.value: 0,
        }

        fire_grid = []

        for row in range(GRID_SIZE):
            grid_row = []

            for col in range(GRID_SIZE):
                state = self.grid_manager.get_cell(row, col).state

                if state not in state_mapping:
                    raise ValueError(
                        f"Unsupported fire state at ({row}, {col}): {state}"
                    )

                grid_row.append(state_mapping[state])

            fire_grid.append(grid_row)

        return fire_grid

    def build_ai_threatened_cells(
        self,
        risk_grid: Optional[list[list[float]]],
    ) -> Optional[list[tuple[int, int]]]:
        """
        None means no valid prediction is available.
        An empty list means a valid prediction found no threatened cells.
        """
        if risk_grid is None:
            return None

        if (
            len(risk_grid) != GRID_SIZE
            or any(len(row) != GRID_SIZE for row in risk_grid)
        ):
            return None

        threatened = []

        for row in range(GRID_SIZE):
            for col in range(GRID_SIZE):
                probability = risk_grid[row][col]

                if (
                    isinstance(probability, (int, float))
                    and not isinstance(probability, bool)
                    and math.isfinite(float(probability))
                    and 0.0 <= float(probability) <= 1.0
                    and float(probability) >= IMPACT_PREDICTED_PROB_THRESHOLD
                ):
                    threatened.append((row, col))

        return threatened

    def _to_ai_wind_from_deg(self) -> float:
        """
        Convert backend wind bearing (TOWARD, clockwise from North) into the
        AI service meteorological bearing (FROM, clockwise from North),
        normalized strictly into [0.0, 360.0).
        """
        value = float(self.wind_direction_degrees)
        if not math.isfinite(value):
            raise ValueError(
                f"wind_direction_degrees must be finite, got {value!r}"
            )
        converted = (value + 180.0) % 360.0
        if converted >= 360.0:
            converted = 0.0
        return converted

    def _validated_ai_wind_speed(self) -> float:
        """
        Validate session wind speed for AI assessment payloads.
        Requires a finite, non-negative float (does not clamp or sanitize).
        """
        value = float(self.wind_speed)
        if not math.isfinite(value) or value < 0.0:
            raise ValueError(
                "wind_speed must be finite and non-negative"
            )
        return value

    def build_ai_exposure_request(
        self,
        firefighter,
        risk_grid: Optional[list[list[float]]],
    ) -> dict[str, Any]:
        """Build one AI exposure request for one firefighter."""
        return {
            "incident_id": self.simulation_id,
            "simulation_step": self.fire_engine.metrics.current_step,
            "fire_grid": self.build_ai_fire_grid(),
            "predicted_threatened_cells": self.build_ai_threatened_cells(
                risk_grid
            ),
            "firefighter_id": firefighter.unit_id,
            "station_id": firefighter.station_id,
            "firefighter_row": firefighter.row,
            "firefighter_col": firefighter.col,
            "wind": {
                "wind_speed_mps": self._validated_ai_wind_speed(),
                "wind_direction_deg": self._to_ai_wind_from_deg(),
            },
        }

    def build_ai_impact_request(
        self,
        risk_grid: Optional[list[list[float]]],
    ) -> dict[str, Any]:
        """Build a regional impact request from backend simulation state."""
        regions = []

        category_mapping = {
            "forest": "ENVIRONMENTAL",
            "habitat": "ENVIRONMENTAL",
            "residential_demo": "RESIDENTIAL",
            "infrastructure_demo": "INFRASTRUCTURE",
            "road_corridor_demo": "INFRASTRUCTURE",
        }

        for zone in self.env_metadata.get("zones", []):
            category = zone.get("category", "other")

            cells = [
                (row, col)
                for row in range(
                    int(zone["row_start"]),
                    int(zone["row_end"]) + 1,
                )
                for col in range(
                    int(zone["col_start"]),
                    int(zone["col_end"]) + 1,
                )
            ]

            regions.append({
                "region_id": zone["region_id"],
                "region_type": category_mapping.get(category, "OTHER"),
                "cells": cells,
                "asset_data": {
                    "name": zone.get("name"),
                    "is_demo_metadata": zone.get("is_demo_metadata", True),
                    "notes": zone.get("notes"),
                },
            })

        environmental_cells = [
            self.env_manager.get_cell(row, col)
            for row in range(GRID_SIZE)
            for col in range(GRID_SIZE)
        ]

        def valid_mean(attribute: str) -> Optional[float]:
            values = []

            for cell in environmental_cells:
                value = getattr(cell, attribute)

                if (
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and math.isfinite(float(value))
                    and 0.0 <= float(value) <= 1.0
                ):
                    values.append(float(value))

            return sum(values) / len(values) if values else None

        return {
            "incident_id": self.simulation_id,
            "simulation_step": self.fire_engine.metrics.current_step,
            "fire_grid": self.build_ai_fire_grid(),
            "predicted_threatened_cells": self.build_ai_threatened_cells(
                risk_grid
            ),
            "regions": regions,
            "environment": {
                "wind": {
                    "wind_speed_mps": self._validated_ai_wind_speed(),
                    "wind_direction_deg": self._to_ai_wind_from_deg(),
                },
                "mean_fuel_density": valid_mean("vegetation_density"),
                "mean_fuel_moisture": valid_mean("moisture"),
            },
        }

    def to_status_dict(self) -> dict[str, Any]:
        metrics = self.fire_engine.get_metrics()
        total_resource_consumed = round(
            sum(u.total_resource_consumed for u in self.firefighter_agent.get_all_units()),
            2,
        )
        return {
            "simulation_id": self.simulation_id,
            "status": self.status,
            "is_running": self.is_running,
            "is_completed": self.is_completed,
            "current_step": metrics["current_step"],
            "elapsed_minutes": metrics["elapsed_minutes"],
            "seed": self.seed,
            "scenario_name": self.scenario_name,
            "data_source": self.env_metadata.get("data_source", "synthetic_demo"),
            "is_demo": bool(self.env_metadata.get("is_demo", True)),
            "geography_note": self.env_metadata.get("geography_note"),
            "grid": self.grid_manager.get_grid_summary(),
            "fire_metrics": {**metrics, "resource_consumed": total_resource_consumed},
            "team_status": self.coordinator.get_team_status(),
            "alerts_count": len(self.alert_dispatch.alerts),
            "unacknowledged_alerts": sum(
                1 for a in self.alert_dispatch.alerts.values()
                if a["acknowledgement_status"] == "unacknowledged"
            ),
            "created_at": self.created_at,
        }


class SimulationOrchestrator:
    """
    Manages multiple isolated SimulationSession instances + SQLite + AI adapter.

    Persistence note (known limitation):
    - Active simulation sessions (`self.sessions`) are currently held in-memory
      and are lost when the backend process restarts (they are not rehydrated).
    - Persisted simulation metadata, metrics history, alerts, dispatch plans,
      regional impacts, recommendations, and baseline-vs-optimised evaluations
      remain stored in SQLite (`backend/data/fireline.db`).
    """

    def __init__(
        self,
        *,
        db: Optional[FirelineDatabase] = None,
        ai_client: Optional[AIServiceClient] = None,
    ):
        self.db = db if db is not None else FirelineDatabase()
        self.ai_client = ai_client if ai_client is not None else AIServiceClient()
        self.sessions: dict[str, SimulationSession] = {}
        self.last_simulation_id: Optional[str] = None

    def _get(self, simulation_id: str) -> SimulationSession:
        session = self.sessions.get(simulation_id)
        if session is None:
            raise KeyError(f"Simulation '{simulation_id}' not found")
        return session

    def _persist_session(self, session: SimulationSession) -> None:
        st = session.to_status_dict()
        self.db.upsert_simulation({
            "simulation_id": session.simulation_id,
            "status": session.status,
            "current_step": st["current_step"],
            "elapsed_minutes": st["elapsed_minutes"],
            "seed": session.seed,
            "scenario_name": session.scenario_name,
            "data_source": st["data_source"],
            "is_demo": st["is_demo"],
            "propagation_enabled": session.fire_engine.enable_propagation,
            "metadata": {
                "wind_speed": session.wind_speed,
                "wind_direction_degrees": session.wind_direction_degrees,
                "moisture_base": session.moisture_base,
                "vegetation_base": session.vegetation_base,
            },
            "created_at": session.created_at,
        })
        for station in session.alert_dispatch.list_stations():
            self.db.upsert_station(session.simulation_id, station)
        for u in session.firefighter_agent.get_all_units():
            self.db.upsert_firefighter(session.simulation_id, u.to_dict())

    def create_simulation(
        self,
        simulation_id: str,
        *,
        seed: int = DEFAULT_RANDOM_SEED,
        scenario_name: str = "demo_nilgiris_ridge",
        wind_speed: float = 9.5,
        wind_direction_degrees: float = 80.0,
        moisture_base: float = 0.24,
        vegetation_base: float = 0.78,
        initial_ignition: Optional[tuple[int, int]] = (30, 24),
        load_demo_assets: bool = True,
    ) -> dict[str, Any]:
        if simulation_id in self.sessions:
            raise ValueError(f"Simulation ID '{simulation_id}' already exists")

        session = SimulationSession(
            simulation_id,
            seed=seed,
            scenario_name=scenario_name,
            wind_speed=wind_speed,
            wind_direction_degrees=wind_direction_degrees,
            moisture_base=moisture_base,
            vegetation_base=vegetation_base,
            initial_ignition=initial_ignition,
            load_demo_assets=load_demo_assets,
        )
        self.sessions[simulation_id] = session
        self.last_simulation_id = simulation_id
        self._persist_session(session)
        self.db.record_metrics(
            simulation_id,
            0,
            session.fire_engine.get_metrics(),
            resource_consumed=0.0,
        )
        return session.to_status_dict()

    def list_simulations(self) -> list[dict[str, Any]]:
        return [s.to_status_dict() for s in self.sessions.values()]

    def get_simulation(self, simulation_id: str) -> dict[str, Any]:
        return self._get(simulation_id).to_status_dict()

    def start_simulation(self, simulation_id: str) -> dict[str, Any]:
        session = self._get(simulation_id)
        if session.is_completed:
            raise ValueError("Simulation already completed")
        session.is_running = True
        session.status = "running"
        self._persist_session(session)
        return session.to_status_dict()

    def pause_simulation(self, simulation_id: str) -> dict[str, Any]:
        session = self._get(simulation_id)
        session.is_running = False
        session.status = "completed" if session.is_completed else "paused"
        self._persist_session(session)
        return session.to_status_dict()

    def reset_simulation(self, simulation_id: str) -> dict[str, Any]:
        session = self._get(simulation_id)
        session.reset()
        self.db.reset_simulation_records(simulation_id)
        self._persist_session(session)
        self.db.record_metrics(simulation_id, 0, session.fire_engine.get_metrics(), 0.0)
        return session.to_status_dict()

    def ignite_cell(self, simulation_id: str, row: int, col: int) -> dict[str, Any]:
        session = self._get(simulation_id)
        if session.is_completed:
            raise ValueError("Cannot ignite cell in a completed simulation")
        session.fire_engine.ignite_cell(row, col)
        metrics = session.fire_engine.get_metrics()
        self._persist_session(session)
        return {
            "simulation_id": simulation_id,
            "row": row,
            "col": col,
            "fire_metrics": metrics,
        }
    def _run_ai_assessments(
        self,
        session: SimulationSession,
        risk_grid: Optional[list[list[float]]],
    ) -> None:
        """
        Execute supplementary AI regional impact and per-firefighter exposure
        assessments using bounded parallel HTTP calls.

        Strictly read-only / supplementary:
        - Preserves each complete adapter envelope returned by `self.ai_client`.
        - Never modifies FireEngine state, firefighter positions, dispatch,
          alert severity, or RegionalImpactEngine results.
        - Never allows AI errors or timeouts to interrupt simulation progression.
        """
        firefighters = session.firefighter_agent.get_all_units()

        # Build request payloads on the calling thread before parallel I/O
        # to avoid concurrent reads during state transitions.
        impact_payload: Optional[dict[str, Any]] = None
        impact_build_error: Optional[str] = None
        try:
            impact_payload = session.build_ai_impact_request(risk_grid)
        except Exception as exc:
            impact_build_error = str(exc)

        exposure_payloads: dict[str, dict[str, Any]] = {}
        exposure_results: dict[str, dict[str, Any]] = {}
        for firefighter in firefighters:
            try:
                exposure_payloads[firefighter.unit_id] = (
                    session.build_ai_exposure_request(firefighter, risk_grid)
                )
            except Exception as exc:
                exposure_results[firefighter.unit_id] = {
                    "available": False,
                    "status": "error",
                    "error": str(exc),
                    "assessment": None,
                }

        impact_result: Optional[dict[str, Any]] = None
        if impact_build_error is not None:
            impact_result = {
                "available": False,
                "status": "error",
                "error": impact_build_error,
                "assessment": None,
            }

        total_tasks = (1 if impact_payload is not None else 0) + len(exposure_payloads)
        if total_tasks > 0:
            max_workers = min(total_tasks, 6)
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                future_map = {}

                if impact_payload is not None:
                    fut = executor.submit(
                        self.ai_client.assess_impact,
                        impact_payload,
                    )
                    future_map[fut] = ("impact", None)

                for unit_id, payload in exposure_payloads.items():
                    fut = executor.submit(
                        self.ai_client.assess_exposure,
                        payload,
                    )
                    future_map[fut] = ("exposure", unit_id)

                for future in as_completed(future_map):
                    kind, unit_id = future_map[future]
                    try:
                        raw_result = future.result()
                        if not isinstance(raw_result, dict):
                            result = {
                                "available": False,
                                "status": "error",
                                "error": (
                                    f"Unexpected AI {kind} response type: "
                                    f"{type(raw_result).__name__}"
                                ),
                                "assessment": None,
                            }
                        else:
                            result = raw_result
                    except Exception as exc:
                        result = {
                            "available": False,
                            "status": "error",
                            "error": str(exc),
                            "assessment": None,
                        }

                    if kind == "impact":
                        impact_result = result
                    elif unit_id is not None:
                        exposure_results[unit_id] = result

        # Store complete envelopes and derive accurate aggregate status values.
        session.latest_ai_impact = impact_result
        if impact_result is None:
            session.ai_assessment_status["impact"] = "not_applicable"
        elif impact_result.get("available") is True:
            session.ai_assessment_status["impact"] = "available"
        elif impact_result.get("status") in ("timeout", "unavailable"):
            session.ai_assessment_status["impact"] = "unavailable"
        else:
            session.ai_assessment_status["impact"] = "error"

        session.latest_ai_exposure = exposure_results
        if not firefighters:
            session.ai_assessment_status["exposure"] = "not_applicable"
        else:
            available_count = sum(
                1 for res in exposure_results.values() if res.get("available") is True
            )
            if available_count == len(firefighters):
                session.ai_assessment_status["exposure"] = "available"
            elif available_count > 0:
                session.ai_assessment_status["exposure"] = "partial"
            elif any(
                res.get("status") not in ("timeout", "unavailable")
                for res in exposure_results.values()
            ):
                session.ai_assessment_status["exposure"] = "error"
            else:
                session.ai_assessment_status["exposure"] = "unavailable"

    def advance_step(
        self,
        simulation_id: str,
        *,
        auto_respond: bool = True,
        allow_auto_start: bool = False,
        refresh_ai: bool = False,
    ) -> dict[str, Any]:
        session = self._get(simulation_id)
        if session.is_completed:
            raise ValueError("Simulation already completed")
        if not session.is_running:
            if allow_auto_start:
                session.is_running = True
                session.status = "running"
            else:
                raise ValueError("Simulation is not running")

        # Tactical unit allocation, movement (no teleport), and suppression
        alloc_report = None
        if auto_respond:
            targets = session.fire_engine.get_frontier_targets(max_targets=16)
            alloc_report = session.allocator.allocate_optimised(
                targets,
                zone_weights=session.zone_weights,
                spread_bearing_degrees=session.wind_direction_degrees,
                allow_multi_step=True,
            )
            for alloc in alloc_report["allocations"]:
                uid = alloc["unit_id"]
                unit = session.firefighter_agent.get_unit(uid)
                if unit.status == UnitStatus.AVAILABLE and unit.remaining_resource > 0:
                    session.firefighter_agent.deploy_unit(uid)
                    tr, tc = int(alloc["target_row"]), int(alloc["target_col"])
                    session.active_targets[uid] = (tr, tc)
                    unit.assignment = {
                        "target_row": tr,
                        "target_col": tc,
                        "priority": alloc["priority"],
                        "reason": alloc["reason"],
                    }

            for unit in session.firefighter_agent.get_all_units():
                if unit.status == UnitStatus.DEPLOYED and unit.unit_id in session.active_targets:
                    tr, tc = session.active_targets[unit.unit_id]
                    move_info = session.firefighter_agent.step_toward(
                        unit.unit_id, tr, tc, allow_deployed=True
                    )
                    if move_info["arrived"] or move_info["remaining_distance"] <= 1:
                        cost = min(20.0, unit.remaining_resource)
                        if cost > 0:
                            session.firefighter_agent.consume_resource(unit.unit_id, cost)
                            session.fire_engine.suppress_cell(tr, tc, strength=0.85)
                        del session.active_targets[unit.unit_id]
                        unit.assignment = None
                        session.firefighter_agent.start_cooldown(unit.unit_id, steps=1)
                elif unit.status == UnitStatus.REFILLING:
                    session.firefighter_agent.refill_unit(unit.unit_id)

            session.firefighter_agent.advance_cooldowns()

        # Advance physics fire engine
        metrics = session.fire_engine.advance_step()
        if metrics["current_step"] >= MAX_SIMULATION_STEPS:
            session.is_running = False
            session.is_completed = True
            session.status = "completed"

        # Optional AI prediction refresh (never blocks simulation if offline)
        if refresh_ai:
            self.fetch_predictions(simulation_id)

        # Build risk grid from live AI if available, else engine estimate
        risk_grid, pred_source, spread_dir = self._active_risk_grid(session)
        # Supplementary AI assessments; never control simulation decisions.
        self._run_ai_assessments(session, risk_grid)

        # Evaluate firefighter alerts and regional impact
        alerts_eval = session.alert_dispatch.evaluate_firefighter_alerts(
            risk_grid=risk_grid,
            prediction_source=pred_source,
        )
        for alert in alerts_eval["new_alerts"]:
            self.db.save_alert(simulation_id, alert)

        impact = session.impact_engine.assess(
            risk_grid=risk_grid,
            prediction_source=pred_source,
            spread_direction=spread_dir,
        )
        self.db.save_regional_impact(simulation_id, impact)
        for rec in impact["recommendations"]:
            self.db.save_recommendation(simulation_id, rec)

        total_res = round(
            sum(u.total_resource_consumed for u in session.firefighter_agent.get_all_units()),
            2,
        )
        self._persist_session(session)
        self.db.record_metrics(simulation_id, metrics["current_step"], metrics, total_res)

        return {
            "simulation_id": simulation_id,
            "current_step": metrics["current_step"],
            "elapsed_minutes": metrics["elapsed_minutes"],
            "is_running": session.is_running,
            "is_completed": session.is_completed,
            "fire_metrics": {**metrics, "resource_consumed": total_res},
            "changed_cells": session.fire_engine.last_changed_cells,
            "allocation": alloc_report,
            "new_alerts_count": len(alerts_eval["new_alerts"]),
            "overall_severity": impact["overall_severity"],
            "prediction_source": pred_source,
            "ai_assessments": {
                "status": session.ai_assessment_status,
                "exposure": session.latest_ai_exposure,
                "regional_impact": session.latest_ai_impact,
            },
        }

    def _active_risk_grid(
        self, session: SimulationSession
    ) -> tuple[list[list[float]], str, Optional[dict[str, Any]]]:
        ai = session.latest_ai_result
        if ai and ai.get("available") and ai.get("predictions"):
            preds = ai["predictions"]
            if preds.get("prediction_step") == session.fire_engine.metrics.current_step:
                grid = [[0.0 for _ in range(GRID_SIZE)] for _ in range(GRID_SIZE)]
                for item in preds.get("cell_predictions", []):
                    grid[item["row"]][item["col"]] = float(item["predicted_spread_probability"])
                return grid, "ai_service", preds.get("predicted_spread_direction")
        engine_grid = session.fire_engine.estimate_next_step_risk_grid()
        spread_dir = {
            "bearing_degrees": session.wind_direction_degrees,
            "convention": "Bearing wind favors TOWARD (clockwise from North).",
        }
        return engine_grid, "simulation_engine_estimate", spread_dir

    def get_grid_snapshot(self, simulation_id: str) -> dict[str, Any]:
        session = self._get(simulation_id)
        risk_grid, pred_source, _ = self._active_risk_grid(session)

        cells: list[dict[str, Any]] = []
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                gc = session.grid_manager.get_cell(r, c)
                ec = session.env_manager.get_cell(r, c)
                prob = float(risk_grid[r][c])
                if prob >= 0.75:
                    rl = "critical"
                elif prob >= 0.50:
                    rl = "high"
                elif prob >= 0.25:
                    rl = "moderate"
                elif prob > 0.0:
                    rl = "low"
                else:
                    rl = "none"
                cells.append({
                    "row": r,
                    "col": c,
                    "fire_state": gc.state,
                    "predicted_spread_probability": round(prob, 4),
                    "risk_level": rl,
                    "elevation_m": ec.elevation_m,
                    "slope_degrees": ec.slope_degrees,
                    "vegetation_density": ec.vegetation_density,
                    "moisture": ec.moisture,
                    "wind_speed": ec.wind_speed,
                    "wind_direction_degrees": ec.wind_direction_degrees,
                })

        return {
            "simulation_id": simulation_id,
            "current_step": session.fire_engine.metrics.current_step,
            "elapsed_minutes": session.fire_engine.metrics.current_step * SIMULATION_INTERVAL_MINUTES,
            "prediction_source": pred_source,
            "data_source": session.env_metadata.get("data_source", "synthetic_demo"),
            "is_demo": bool(session.env_metadata.get("is_demo", True)),
            "metadata": {
                "rows": GRID_SIZE,
                "cols": GRID_SIZE,
                "cell_size_meters": CELL_SIZE_METERS,
                "crs": session.env_metadata.get("crs"),
                "origin": session.env_metadata.get("origin"),
                "geography_note": session.env_metadata.get("geography_note"),
                "zones": session.env_metadata.get("zones", []),
                "ignition_points": session.fire_engine.ignition_points,
            },
            "cells": cells,
        }

    def get_metrics(self, simulation_id: str) -> dict[str, Any]:
        session = self._get(simulation_id)
        m = session.fire_engine.get_metrics()
        total_res = round(
            sum(u.total_resource_consumed for u in session.firefighter_agent.get_all_units()),
            2,
        )
        return {
            "simulation_id": simulation_id,
            **m,
            "resource_consumed": total_res,
            "history": self.db.get_metrics_history(simulation_id),
            "model_metadata": session.fire_engine.get_model_metadata(),
        }

    def get_units(self, simulation_id: str) -> list[dict[str, Any]]:
        session = self._get(simulation_id)
        return [u.to_dict() for u in session.firefighter_agent.get_all_units()]

    def register_unit(self, simulation_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        session = self._get(simulation_id)
        unit = session.firefighter_agent.register_unit(
            unit_id=payload["unit_id"],
            callsign=payload.get("callsign", payload["unit_id"]),
            station_id=payload.get("station_id"),
            row=int(payload["row"]),
            col=int(payload["col"]),
            capacity=float(payload["capacity"]),
            movement_range=int(payload["movement_range"]),
            initial_resource=payload.get("initial_resource"),
        )
        d = unit.to_dict()
        self.db.upsert_firefighter(simulation_id, d)
        return d

    def fetch_predictions(self, simulation_id: str, horizon_steps: int = 2) -> dict[str, Any]:
        session = self._get(simulation_id)
        step = session.fire_engine.metrics.current_step
        ai_res = self.ai_client.predict_risk(
            simulation_id=simulation_id,
            prediction_step=step,
            cells=session.build_ai_cells_payload(),
            horizon_steps=horizon_steps,
        )
        session.latest_ai_result = ai_res
        return {
            "simulation_id": simulation_id,
            "prediction_step": step,
            "ai_service_available": ai_res["available"],
            "status": ai_res["status"],
            "error": ai_res.get("error"),
            "source": ai_res.get("source"),
            "predictions": ai_res.get("predictions"),
            "meta": ai_res.get("meta"),
            "fetched_at": ai_res.get("fetched_at"),
        }

    def allocate_resources(
        self,
        simulation_id: str,
        strategy: str = "optimised",
    ) -> dict[str, Any]:
        session = self._get(simulation_id)
        targets = session.fire_engine.get_frontier_targets(max_targets=24)
        if strategy == "baseline":
            return session.allocator.allocate_baseline(targets, allow_multi_step=True)
        return session.allocator.allocate_optimised(
            targets,
            zone_weights=session.zone_weights,
            spread_bearing_degrees=session.wind_direction_degrees,
            allow_multi_step=True,
        )

    def run_evaluation(self, params: dict[str, Any]) -> dict[str, Any]:
        result = run_baseline_vs_optimised(
            scenario_name=params.get("scenario_name", "demo_nilgiris_ridge"),
            ignitions=params.get("ignitions"),
            steps=int(params.get("steps", 24)),
            seed=int(params.get("seed", DEFAULT_RANDOM_SEED)),
            wind_speed=float(params.get("wind_speed", 9.5)),
            wind_direction_degrees=float(params.get("wind_direction_degrees", 80.0)),
            moisture_base=float(params.get("moisture_base", 0.24)),
            vegetation_base=float(params.get("vegetation_base", 0.78)),
        )
        self.db.save_evaluation(result)
        return result
