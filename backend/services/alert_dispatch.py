"""
Innovation Feature 1:
Intelligent Firefighter Alert & Multi-Station Emergency Dispatch System.

Provides:
- Fire station registry and personnel availability tracking
- Grounded firefighter danger exposure monitoring (active fire proximity +
  predicted spread probability + downwind exposure)
- Severity-based alert generation (CRITICAL, HIGH, MODERATE, LOW) with
  deduplication and operator acknowledgement
- Approval-based multi-station dispatch planning with escalation when the
  nearest station cannot fulfil staffing requirements
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from backend.config.settings import (
    ALERT_CRITICAL_RADIUS_CELLS,
    ALERT_HIGH_RADIUS_CELLS,
    ALERT_HIGH_RISK_PROB_THRESHOLD,
    ALERT_LOW_RADIUS_CELLS,
    ALERT_MODERATE_RADIUS_CELLS,
    ALERT_MODERATE_RISK_PROB_THRESHOLD,
    CELL_SIZE_METERS,
)
from backend.agents.firefighter import FirefighterAgent
from backend.simulation.fire_engine import FireEngine


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _euclid(r1: int, c1: int, r2: int, c2: int) -> float:
    return math.hypot(r1 - r2, c1 - c2)


@dataclass
class FireStation:
    station_id: str
    station_name: str
    row: int
    col: int
    total_personnel: int
    available_personnel: int
    deployed_personnel: int = 0
    station_status: str = "operational"  # operational, limited, offline
    is_demo: bool = False
    created_at: str = field(default_factory=_utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "station_id": self.station_id,
            "station_name": self.station_name,
            "location": {"row": self.row, "col": self.col},
            "total_personnel": self.total_personnel,
            "available_personnel": self.available_personnel,
            "deployed_personnel": self.deployed_personnel,
            "station_status": self.station_status,
            "is_demo": self.is_demo,
            "created_at": self.created_at,
        }


class AlertDispatchManager:
    """Manages firefighter danger alerts, fire stations, and multi-station dispatch."""

    def __init__(
        self,
        simulation_id: str,
        firefighter_agent: FirefighterAgent,
        fire_engine: FireEngine,
        *,
        critical_radius_cells: float = ALERT_CRITICAL_RADIUS_CELLS,
        high_radius_cells: float = ALERT_HIGH_RADIUS_CELLS,
        moderate_radius_cells: float = ALERT_MODERATE_RADIUS_CELLS,
        low_radius_cells: float = ALERT_LOW_RADIUS_CELLS,
        high_risk_prob_threshold: float = ALERT_HIGH_RISK_PROB_THRESHOLD,
        moderate_risk_prob_threshold: float = ALERT_MODERATE_RISK_PROB_THRESHOLD,
    ):
        self.simulation_id = simulation_id
        self.firefighter_agent = firefighter_agent
        self.fire_engine = fire_engine

        self.critical_radius = float(critical_radius_cells)
        self.high_radius = float(high_radius_cells)
        self.moderate_radius = float(moderate_radius_cells)
        self.low_radius = float(low_radius_cells)
        self.high_risk_prob = float(high_risk_prob_threshold)
        self.moderate_risk_prob = float(moderate_risk_prob_threshold)

        self.stations: dict[str, FireStation] = {}
        self.alerts: dict[str, dict[str, Any]] = {}
        self._dedup_index: dict[str, str] = {}  # dedup_key -> alert_id
        self.dispatch_plans: dict[str, dict[str, Any]] = {}
        self._committed_personnel_by_incident: dict[str, set[str]] = {}

    def get_thresholds(self) -> dict[str, float]:
        return {
            "critical_radius_cells": self.critical_radius,
            "high_radius_cells": self.high_radius,
            "moderate_radius_cells": self.moderate_radius,
            "low_radius_cells": self.low_radius,
            "high_risk_prob_threshold": self.high_risk_prob,
            "moderate_risk_prob_threshold": self.moderate_risk_prob,
            "cell_size_meters": float(CELL_SIZE_METERS),
        }

    # ------------------------------------------------------------------
    # Station registry
    # ------------------------------------------------------------------

    def register_station(
        self,
        *,
        station_id: str,
        station_name: str,
        row: int,
        col: int,
        total_personnel: int,
        available_personnel: Optional[int] = None,
        station_status: str = "operational",
        is_demo: bool = False,
    ) -> FireStation:
        if station_id in self.stations:
            raise ValueError(f"Station '{station_id}' already registered")
        if not self.fire_engine.grid_manager.is_valid_coordinate(row, col):
            raise ValueError("Invalid station coordinates")
        if total_personnel < 0:
            raise ValueError("total_personnel cannot be negative")
        avail = total_personnel if available_personnel is None else int(available_personnel)
        if not (0 <= avail <= total_personnel):
            raise ValueError("available_personnel must be between 0 and total_personnel")
        if station_status not in ("operational", "limited", "offline"):
            raise ValueError("Invalid station_status")

        station = FireStation(
            station_id=station_id,
            station_name=station_name,
            row=int(row),
            col=int(col),
            total_personnel=int(total_personnel),
            available_personnel=avail,
            deployed_personnel=int(total_personnel - avail),
            station_status=station_status,
            is_demo=is_demo,
        )
        self.stations[station_id] = station
        return station

    def get_station(self, station_id: str) -> FireStation:
        station = self.stations.get(station_id)
        if station is None:
            raise ValueError(f"Unknown fire station '{station_id}'")
        return station

    def list_stations(self) -> list[dict[str, Any]]:
        return [s.to_dict() for s in self.stations.values()]

    def find_nearest_eligible_stations(
        self,
        row: int,
        col: int,
    ) -> list[tuple[FireStation, float]]:
        eligible = [
            (s, _euclid(s.row, s.col, row, col))
            for s in self.stations.values()
            if s.station_status in ("operational", "limited") and s.available_personnel > 0
        ]
        eligible.sort(key=lambda item: (item[1], -item[0].available_personnel))
        return eligible

    # ------------------------------------------------------------------
    # Danger monitoring & alert generation
    # ------------------------------------------------------------------

    def evaluate_firefighter_alerts(
        self,
        *,
        incident_id: Optional[str] = None,
        risk_grid: Optional[list[list[float]]] = None,
        prediction_source: str = "simulation_engine_estimate",
    ) -> dict[str, Any]:
        """
        Inspect every registered firefighter against active burning cells and
        predicted spread risk. Generates deduplicated alerts only when actual
        proximity or risk thresholds are crossed.
        """
        inc_id = incident_id or f"INC-{self.simulation_id}"
        burning_cells = self.fire_engine.get_active_burning_cells()
        units = self.firefighter_agent.get_all_units()

        if not burning_cells:
            return {
                "incident_id": inc_id,
                "active_burning_cells": 0,
                "evaluated_units": len(units),
                "new_alerts": [],
                "deduplicated_skipped": 0,
                "total_alerts": len(self.alerts),
                "prediction_source": prediction_source,
            }

        if risk_grid is None and self.fire_engine.enable_propagation:
            risk_grid = self.fire_engine.estimate_next_step_risk_grid()

        new_alerts: list[dict[str, Any]] = []
        dedup_skipped = 0

        for unit in units:
            # Nearest active fire cell
            nearest_dist = min(
                _euclid(unit.row, unit.col, br, bc) for br, bc in burning_cells
            )
            nearest_fire_m = round(nearest_dist * CELL_SIZE_METERS, 1)

            # Local predicted spread risk (if available)
            local_prob = 0.0
            max_nearby_prob = 0.0
            if risk_grid is not None:
                local_prob = float(risk_grid[unit.row][unit.col])
                for dr in range(-2, 3):
                    for dc in range(-2, 3):
                        nr, nc = unit.row + dr, unit.col + dc
                        if self.fire_engine.grid_manager.is_valid_coordinate(nr, nc):
                            p = float(risk_grid[nr][nc])
                            if p > max_nearby_prob:
                                max_nearby_prob = p

            # Determine severity based on explicit documented thresholds
            severity: Optional[str] = None
            risk_reason: str = ""
            recommended_action: str = ""

            if nearest_dist <= self.critical_radius or local_prob >= 0.80:
                severity = "CRITICAL"
                risk_reason = (
                    f"Unit is {nearest_dist:.1f} cells ({nearest_fire_m:.0f}m) from active fire "
                    f"(critical threshold <= {self.critical_radius} cells); local spread prob={local_prob:.2f}."
                )
                recommended_action = (
                    "Immediate tactical withdrawal to designated safety zone and "
                    "supervisor check-in required."
                )
            elif (
                nearest_dist <= self.high_radius
                or local_prob >= self.high_risk_prob
                or max_nearby_prob >= 0.70
            ):
                severity = "HIGH"
                risk_reason = (
                    f"Active fire at {nearest_dist:.1f} cells ({nearest_fire_m:.0f}m) or "
                    f"predicted spread risk ({max_nearby_prob:.2f} nearby, {local_prob:.2f} local) "
                    f"threatens unit location (source: {prediction_source})."
                )
                recommended_action = (
                    "Reassess escape route, maintain flank distance, and prepare rapid repositioning."
                )
            elif (
                nearest_dist <= self.moderate_radius
                or max_nearby_prob >= self.moderate_risk_prob
            ):
                severity = "MODERATE"
                risk_reason = (
                    f"Unit approaching elevated-risk perimeter at {nearest_dist:.1f} cells "
                    f"({nearest_fire_m:.0f}m); nearby spread prob={max_nearby_prob:.2f}."
                )
                recommended_action = (
                    "Monitor wind shifts and keep communications channel active with incident command."
                )
            elif nearest_dist <= self.low_radius:
                severity = "LOW"
                risk_reason = (
                    f"Precautionary proximity advisory: active fire {nearest_dist:.1f} cells "
                    f"({nearest_fire_m:.0f}m) away (low advisory threshold <= {self.low_radius} cells)."
                )
                recommended_action = "Log situational awareness advisory; no withdrawal required."

            if severity is None:
                continue

            # Deduplicate identical unchanged condition per incident + firefighter + severity
            dedup_key = f"{inc_id}:{unit.unit_id}:{severity}"
            if dedup_key in self._dedup_index:
                existing_id = self._dedup_index[dedup_key]
                existing = self.alerts.get(existing_id)
                if existing and existing.get("acknowledgement_status") == "unacknowledged":
                    dedup_skipped += 1
                    continue

            alert_id = f"ALT-{uuid.uuid4().hex[:8].upper()}"
            alert = {
                "alert_id": alert_id,
                "incident_id": inc_id,
                "firefighter_id": unit.unit_id,
                "station_id": unit.station_id,
                "severity": severity,
                "dedup_key": dedup_key,
                "message": (
                    f"{severity} exposure alert for {unit.callsign or unit.unit_id} "
                    f"at ({unit.row}, {unit.col}) — {nearest_fire_m:.0f}m from active fire."
                ),
                "location": {"row": unit.row, "col": unit.col},
                "distance_to_fire": round(nearest_dist, 2),
                "distance_to_fire_meters": nearest_fire_m,
                "local_spread_probability": round(local_prob, 4),
                "prediction_source": prediction_source,
                "risk_reason": risk_reason,
                "recommended_action": recommended_action,
                "created_at": _utc_now(),
                "acknowledgement_status": "unacknowledged",
                "acknowledged_by": None,
                "acknowledged_at": None,
            }
            self.alerts[alert_id] = alert
            self._dedup_index[dedup_key] = alert_id
            new_alerts.append(alert)

        return {
            "incident_id": inc_id,
            "active_burning_cells": len(burning_cells),
            "evaluated_units": len(units),
            "new_alerts": new_alerts,
            "deduplicated_skipped": dedup_skipped,
            "total_alerts": len(self.alerts),
            "prediction_source": prediction_source,
            "thresholds": self.get_thresholds(),
        }

    def list_alerts(self, severity: Optional[str] = None) -> list[dict[str, Any]]:
        items = list(self.alerts.values())
        if severity:
            sev = severity.upper()
            items = [a for a in items if a["severity"] == sev]
        order = {"CRITICAL": 0, "HIGH": 1, "MODERATE": 2, "LOW": 3}
        items.sort(key=lambda a: (order.get(a["severity"], 9), a["created_at"]), reverse=False)
        return items

    def acknowledge_alert(
        self,
        alert_id: str,
        acknowledged_by: str = "incident_commander",
    ) -> dict[str, Any]:
        alert = self.alerts.get(alert_id)
        if alert is None:
            raise ValueError(f"Unknown alert '{alert_id}'")
        alert["acknowledgement_status"] = "acknowledged"
        alert["acknowledged_by"] = acknowledged_by
        alert["acknowledged_at"] = _utc_now()
        return alert

    # ------------------------------------------------------------------
    # Multi-station approval-based emergency dispatch
    # ------------------------------------------------------------------

    def create_dispatch_plan(
        self,
        *,
        incident_id: str,
        incident_row: int,
        incident_col: int,
        personnel_required: int,
        incident_severity: str = "HIGH",
        notes: str = "",
    ) -> dict[str, Any]:
        """
        Compute a multi-station escalation dispatch plan for an incident.
        Does NOT commit/deploy personnel automatically — human operator approval
        is mandatory via approve_dispatch_plan().
        """
        if not self.fire_engine.grid_manager.is_valid_coordinate(incident_row, incident_col):
            raise ValueError("Invalid incident coordinates")
        if personnel_required <= 0:
            raise ValueError("personnel_required must be positive")
        sev = incident_severity.upper()
        if sev not in ("CRITICAL", "HIGH", "MODERATE", "LOW"):
            raise ValueError("Invalid incident_severity")

        eligible = self.find_nearest_eligible_stations(incident_row, incident_col)
        remaining_need = int(personnel_required)
        assigned_total = 0
        nearest_station_id: Optional[str] = None
        supporting_stations: list[dict[str, Any]] = []
        assigned_units: list[str] = []

        # Collect available unit IDs not already committed to another active incident
        committed_elsewhere: set[str] = set()
        for other_inc, unit_set in self._committed_personnel_by_incident.items():
            if other_inc != incident_id:
                committed_elsewhere.update(unit_set)

        for idx, (station, dist_cells) in enumerate(eligible):
            if remaining_need <= 0:
                break
            if idx == 0:
                nearest_station_id = station.station_id

            take = min(station.available_personnel, remaining_need)
            remaining_need -= take
            assigned_total += take

            # Map available units stationed here if registered (prevent double-assignment)
            station_units = [
                u.unit_id
                for u in self.firefighter_agent.get_all_units()
                if u.station_id == station.station_id
                and u.status.value == "available"
                and u.unit_id not in committed_elsewhere
                and u.unit_id not in assigned_units
            ]
            assigned_units.extend(station_units[:take])

            supporting_stations.append({
                "station_id": station.station_id,
                "station_name": station.station_name,
                "location": {"row": station.row, "col": station.col},
                "distance_cells": round(dist_cells, 2),
                "distance_meters": round(dist_cells * CELL_SIZE_METERS, 1),
                "role": "primary_nearest" if idx == 0 else "supporting_escalation",
                "available_before": station.available_personnel,
                "personnel_requested": take,
                "station_status": station.station_status,
            })

        dispatch_id = f"DSP-{uuid.uuid4().hex[:8].upper()}"
        plan = {
            "dispatch_id": dispatch_id,
            "simulation_id": self.simulation_id,
            "incident_id": incident_id,
            "incident_location": {"row": incident_row, "col": incident_col},
            "incident_severity": sev,
            "nearest_station": nearest_station_id,
            "supporting_stations": supporting_stations,
            "assigned_units": assigned_units,
            "personnel_required": int(personnel_required),
            "personnel_assigned": 0,  # Becomes assigned_total ONLY after human approval
            "personnel_requested": assigned_total,
            "remaining_shortage": remaining_need,
            "approval_status": "pending_approval",
            "requires_human_approval": True,
            "approved_by": None,
            "approved_at": None,
            "notes": notes or (
                "No eligible operational stations with available personnel found."
                if not supporting_stations
                else (
                    "Full staffing requirement can be met pending operator approval."
                    if remaining_need == 0
                    else (
                        f"Escalated across {len(supporting_stations)} station(s); "
                        f"remaining shortage of {remaining_need} personnel requires mutual aid."
                    )
                )
            ),
            "created_at": _utc_now(),
        }
        self.dispatch_plans[dispatch_id] = plan
        return plan

    def approve_dispatch_plan(
        self,
        dispatch_id: str,
        *,
        approved_by: str = "authorized_operator",
        decision: str = "approve",
    ) -> dict[str, Any]:
        """
        Human-in-the-loop approval step.
        Commits personnel from stations ONLY when decision == 'approve'.
        """
        plan = self.dispatch_plans.get(dispatch_id)
        if plan is None:
            raise ValueError(f"Unknown dispatch plan '{dispatch_id}'")
        if plan["approval_status"] != "pending_approval":
            raise ValueError(
                f"Dispatch plan is already '{plan['approval_status']}'"
            )

        dec = decision.lower().strip()
        if dec not in ("approve", "reject"):
            raise ValueError("Decision must be 'approve' or 'reject'")

        now = _utc_now()
        if dec == "reject":
            plan["approval_status"] = "rejected"
            plan["approved_by"] = approved_by
            plan["approved_at"] = now
            return plan

        # Re-verify live station availability before committing (avoid race/over-commit)
        committed_total = 0
        for entry in plan["supporting_stations"]:
            station = self.stations.get(entry["station_id"])
            if station is None or station.station_status == "offline":
                entry["personnel_committed"] = 0
                continue
            commit = min(station.available_personnel, int(entry["personnel_requested"]))
            station.available_personnel -= commit
            station.deployed_personnel += commit
            entry["personnel_committed"] = commit
            committed_total += commit

        plan["personnel_assigned"] = committed_total
        plan["remaining_shortage"] = max(0, plan["personnel_required"] - committed_total)
        plan["approval_status"] = "approved"
        plan["approved_by"] = approved_by
        plan["approved_at"] = now

        inc_set = self._committed_personnel_by_incident.setdefault(plan["incident_id"], set())
        inc_set.update(plan.get("assigned_units", []))
        return plan

    def list_dispatch_plans(self) -> list[dict[str, Any]]:
        return sorted(
            self.dispatch_plans.values(),
            key=lambda p: p["created_at"],
            reverse=True,
        )
