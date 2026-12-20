"""
SQLite persistence layer for The Fireline platform (backend/data/fireline.db).

Keeps the existing wildlife prototype database (backend/wildlife_observations.db)
completely separate and untouched.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator, Optional

from backend.config.settings import DATABASE_PATH


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class FirelineDatabase:
    """Thread-safe SQLite repository with explicit transactions."""

    def __init__(self, db_path: Optional[str | Path] = None):
        self.db_path = Path(db_path) if db_path is not None else Path(DATABASE_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def _connection(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self._connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS simulations (
                    simulation_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    current_step INTEGER NOT NULL DEFAULT 0,
                    elapsed_minutes INTEGER NOT NULL DEFAULT 0,
                    seed INTEGER NOT NULL DEFAULT 42,
                    scenario_name TEXT,
                    data_source TEXT NOT NULL DEFAULT 'synthetic_demo',
                    is_demo INTEGER NOT NULL DEFAULT 1,
                    propagation_enabled INTEGER NOT NULL DEFAULT 1,
                    metadata_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS simulation_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    simulation_id TEXT NOT NULL,
                    step INTEGER NOT NULL,
                    elapsed_minutes INTEGER NOT NULL,
                    total_burning_cells INTEGER NOT NULL,
                    total_burned_cells INTEGER NOT NULL,
                    total_burned_area_hectares REAL NOT NULL,
                    containment_time_minutes INTEGER,
                    resource_consumed REAL NOT NULL DEFAULT 0.0,
                    suppressed_cells INTEGER NOT NULL DEFAULT 0,
                    recorded_at TEXT NOT NULL,
                    FOREIGN KEY (simulation_id) REFERENCES simulations(simulation_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS fire_stations (
                    station_id TEXT NOT NULL,
                    simulation_id TEXT NOT NULL,
                    station_name TEXT NOT NULL,
                    row INTEGER NOT NULL,
                    col INTEGER NOT NULL,
                    total_personnel INTEGER NOT NULL,
                    available_personnel INTEGER NOT NULL,
                    deployed_personnel INTEGER NOT NULL DEFAULT 0,
                    station_status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (simulation_id, station_id)
                );

                CREATE TABLE IF NOT EXISTS firefighters (
                    record_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    simulation_id TEXT NOT NULL,
                    unit_id TEXT NOT NULL,
                    callsign TEXT,
                    station_id TEXT,
                    row INTEGER NOT NULL,
                    col INTEGER NOT NULL,
                    capacity REAL NOT NULL,
                    remaining_resource REAL NOT NULL,
                    movement_range INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    cooldown_remaining INTEGER NOT NULL DEFAULT 0,
                    assignment_json TEXT,
                    total_travel_distance INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    UNIQUE (simulation_id, unit_id)
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    alert_id TEXT PRIMARY KEY,
                    simulation_id TEXT NOT NULL,
                    incident_id TEXT NOT NULL,
                    firefighter_id TEXT NOT NULL,
                    station_id TEXT,
                    severity TEXT NOT NULL,
                    dedup_key TEXT NOT NULL,
                    message TEXT NOT NULL,
                    location_json TEXT NOT NULL,
                    distance_to_fire REAL,
                    risk_reason TEXT NOT NULL,
                    recommended_action TEXT NOT NULL,
                    acknowledgement_status TEXT NOT NULL DEFAULT 'unacknowledged',
                    acknowledged_by TEXT,
                    acknowledged_at TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS dispatch_plans (
                    dispatch_id TEXT PRIMARY KEY,
                    simulation_id TEXT NOT NULL,
                    incident_id TEXT NOT NULL,
                    incident_location_json TEXT NOT NULL,
                    incident_severity TEXT NOT NULL,
                    nearest_station_id TEXT,
                    personnel_required INTEGER NOT NULL,
                    personnel_assigned INTEGER NOT NULL,
                    personnel_requested INTEGER NOT NULL,
                    remaining_shortage INTEGER NOT NULL,
                    supporting_stations_json TEXT NOT NULL,
                    assigned_units_json TEXT NOT NULL,
                    approval_status TEXT NOT NULL DEFAULT 'pending_approval',
                    approved_by TEXT,
                    approved_at TEXT,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS regional_impacts (
                    assessment_id TEXT PRIMARY KEY,
                    simulation_id TEXT NOT NULL,
                    incident_id TEXT NOT NULL,
                    step INTEGER NOT NULL,
                    overall_severity TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS emergency_recommendations (
                    action_id TEXT PRIMARY KEY,
                    simulation_id TEXT NOT NULL,
                    incident_id TEXT NOT NULL,
                    region_id TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    recommended_action TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    supporting_evidence_json TEXT NOT NULL,
                    expected_benefit TEXT NOT NULL,
                    potential_consequence_if_delayed TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'proposed',
                    updated_by TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS evaluations (
                    evaluation_id TEXT PRIMARY KEY,
                    scenario_name TEXT NOT NULL,
                    seed INTEGER NOT NULL,
                    steps INTEGER NOT NULL,
                    baseline_json TEXT NOT NULL,
                    optimised_json TEXT NOT NULL,
                    comparison_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            self._migrate_fire_stations_pk_if_needed(conn)

    def _backup_database(self) -> Optional[Path]:
        """Create a consistent SQLite backup file before schema migration."""
        if not self.db_path.exists() or self.db_path.stat().st_size == 0:
            return None
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_path = self.db_path.with_name(f"{self.db_path.name}.backup-{stamp}")
        counter = 1
        while backup_path.exists():
            backup_path = self.db_path.with_name(
                f"{self.db_path.name}.backup-{stamp}-{counter}"
            )
            counter += 1
        src = sqlite3.connect(str(self.db_path), timeout=10.0)
        dst = sqlite3.connect(str(backup_path), timeout=10.0)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        return backup_path

    def _migrate_fire_stations_pk_if_needed(self, conn: sqlite3.Connection) -> None:
        """
        Safely migrate legacy fire_stations schema (single PK on station_id)
        to composite PK (simulation_id, station_id) while preserving all rows
        and backing up the existing database first.
        """
        cols = conn.execute("PRAGMA table_info(fire_stations)").fetchall()
        if not cols:
            return
        pk_cols = [
            row["name"]
            for row in sorted((r for r in cols if r["pk"] > 0), key=lambda r: r["pk"])
        ]
        if pk_cols == ["simulation_id", "station_id"]:
            return

        # Back up the database file prior to altering the table schema
        self._backup_database()

        conn.execute("DROP TABLE IF EXISTS fire_stations_new")
        conn.execute(
            """
            CREATE TABLE fire_stations_new (
                station_id TEXT NOT NULL,
                simulation_id TEXT NOT NULL,
                station_name TEXT NOT NULL,
                row INTEGER NOT NULL,
                col INTEGER NOT NULL,
                total_personnel INTEGER NOT NULL,
                available_personnel INTEGER NOT NULL,
                deployed_personnel INTEGER NOT NULL DEFAULT 0,
                station_status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (simulation_id, station_id)
            )
            """
        )
        conn.execute(
            """
            INSERT INTO fire_stations_new (
                station_id, simulation_id, station_name, row, col,
                total_personnel, available_personnel, deployed_personnel,
                station_status, created_at, updated_at
            )
            SELECT
                station_id, simulation_id, station_name, row, col,
                total_personnel, available_personnel, deployed_personnel,
                station_status, created_at, updated_at
            FROM fire_stations
            """
        )
        conn.execute("DROP TABLE fire_stations")
        conn.execute("ALTER TABLE fire_stations_new RENAME TO fire_stations")

    def upsert_simulation(self, record: dict[str, Any]) -> None:
        now = _utc_now()
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO simulations (
                    simulation_id, status, current_step, elapsed_minutes, seed,
                    scenario_name, data_source, is_demo, propagation_enabled,
                    metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(simulation_id) DO UPDATE SET
                    status = excluded.status,
                    current_step = excluded.current_step,
                    elapsed_minutes = excluded.elapsed_minutes,
                    metadata_json = excluded.metadata_json,
                    updated_at = excluded.updated_at
                """,
                (
                    record["simulation_id"],
                    record["status"],
                    int(record.get("current_step", 0)),
                    int(record.get("elapsed_minutes", 0)),
                    int(record.get("seed", 42)),
                    record.get("scenario_name"),
                    record.get("data_source", "synthetic_demo"),
                    1 if record.get("is_demo", True) else 0,
                    1 if record.get("propagation_enabled", True) else 0,
                    json.dumps(record.get("metadata", {})),
                    record.get("created_at", now),
                    now,
                ),
            )

    def list_simulations(self) -> list[dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM simulations ORDER BY updated_at DESC"
            ).fetchall()
        return [
            {
                **dict(r),
                "is_demo": bool(r["is_demo"]),
                "propagation_enabled": bool(r["propagation_enabled"]),
                "metadata": json.loads(r["metadata_json"] or "{}"),
            }
            for r in rows
        ]

    def record_metrics(
        self,
        simulation_id: str,
        step: int,
        metrics: dict[str, Any],
        resource_consumed: float = 0.0,
    ) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO simulation_metrics (
                    simulation_id, step, elapsed_minutes, total_burning_cells,
                    total_burned_cells, total_burned_area_hectares,
                    containment_time_minutes, resource_consumed,
                    suppressed_cells, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    simulation_id,
                    int(step),
                    int(metrics.get("elapsed_minutes", 0)),
                    int(metrics.get("total_burning_cells", 0)),
                    int(metrics.get("total_burned_cells", 0)),
                    float(metrics.get("total_burned_area_hectares", 0.0)),
                    metrics.get("containment_time_minutes"),
                    float(resource_consumed),
                    int(metrics.get("suppressed_cells", 0)),
                    _utc_now(),
                ),
            )

    def get_metrics_history(self, simulation_id: str) -> list[dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM simulation_metrics
                WHERE simulation_id = ?
                ORDER BY step ASC, id ASC
                """,
                (simulation_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def upsert_station(self, simulation_id: str, station: dict[str, Any]) -> None:
        now = _utc_now()
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO fire_stations (
                    station_id, simulation_id, station_name, row, col,
                    total_personnel, available_personnel, deployed_personnel,
                    station_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(simulation_id, station_id) DO UPDATE SET
                    station_name = excluded.station_name,
                    row = excluded.row,
                    col = excluded.col,
                    total_personnel = excluded.total_personnel,
                    available_personnel = excluded.available_personnel,
                    deployed_personnel = excluded.deployed_personnel,
                    station_status = excluded.station_status,
                    updated_at = excluded.updated_at
                """,
                (
                    station["station_id"],
                    simulation_id,
                    station["station_name"],
                    int(station["location"]["row"]),
                    int(station["location"]["col"]),
                    int(station["total_personnel"]),
                    int(station["available_personnel"]),
                    int(station["deployed_personnel"]),
                    station["station_status"],
                    station.get("created_at", now),
                    now,
                ),
            )

    def upsert_firefighter(self, simulation_id: str, unit: dict[str, Any]) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO firefighters (
                    simulation_id, unit_id, callsign, station_id, row, col,
                    capacity, remaining_resource, movement_range, status,
                    cooldown_remaining, assignment_json, total_travel_distance, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(simulation_id, unit_id) DO UPDATE SET
                    callsign = excluded.callsign,
                    station_id = excluded.station_id,
                    row = excluded.row,
                    col = excluded.col,
                    remaining_resource = excluded.remaining_resource,
                    status = excluded.status,
                    cooldown_remaining = excluded.cooldown_remaining,
                    assignment_json = excluded.assignment_json,
                    total_travel_distance = excluded.total_travel_distance,
                    updated_at = excluded.updated_at
                """,
                (
                    simulation_id,
                    unit["unit_id"],
                    unit.get("callsign", unit["unit_id"]),
                    unit.get("station_id"),
                    int(unit["row"]),
                    int(unit["col"]),
                    float(unit["capacity"]),
                    float(unit["remaining_resource"]),
                    int(unit.get("movement_range", 6)),
                    unit["status"],
                    int(unit.get("cooldown_remaining", 0)),
                    json.dumps(unit.get("assignment")),
                    int(unit.get("total_travel_distance", 0)),
                    _utc_now(),
                ),
            )

    def save_alert(self, simulation_id: str, alert: dict[str, Any]) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO alerts (
                    alert_id, simulation_id, incident_id, firefighter_id, station_id,
                    severity, dedup_key, message, location_json, distance_to_fire,
                    risk_reason, recommended_action, acknowledgement_status,
                    acknowledged_by, acknowledged_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    alert["alert_id"],
                    simulation_id,
                    alert["incident_id"],
                    alert["firefighter_id"],
                    alert.get("station_id"),
                    alert["severity"],
                    alert.get("dedup_key", alert["alert_id"]),
                    alert["message"],
                    json.dumps(alert["location"]),
                    alert.get("distance_to_fire"),
                    alert["risk_reason"],
                    alert["recommended_action"],
                    alert.get("acknowledgement_status", "unacknowledged"),
                    alert.get("acknowledged_by"),
                    alert.get("acknowledged_at"),
                    alert.get("created_at", _utc_now()),
                ),
            )

    def save_dispatch_plan(self, simulation_id: str, plan: dict[str, Any]) -> None:
        now = _utc_now()
        with self._connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO dispatch_plans (
                    dispatch_id, simulation_id, incident_id, incident_location_json,
                    incident_severity, nearest_station_id, personnel_required,
                    personnel_assigned, personnel_requested, remaining_shortage,
                    supporting_stations_json, assigned_units_json, approval_status,
                    approved_by, approved_at, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    plan["dispatch_id"],
                    simulation_id,
                    plan["incident_id"],
                    json.dumps(plan["incident_location"]),
                    plan["incident_severity"],
                    plan.get("nearest_station"),
                    int(plan["personnel_required"]),
                    int(plan["personnel_assigned"]),
                    int(plan["personnel_requested"]),
                    int(plan["remaining_shortage"]),
                    json.dumps(plan.get("supporting_stations", [])),
                    json.dumps(plan.get("assigned_units", [])),
                    plan.get("approval_status", "pending_approval"),
                    plan.get("approved_by"),
                    plan.get("approved_at"),
                    plan.get("notes"),
                    plan.get("created_at", now),
                    now,
                ),
            )

    def save_regional_impact(self, simulation_id: str, assessment: dict[str, Any]) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO regional_impacts (
                    assessment_id, simulation_id, incident_id, step,
                    overall_severity, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    assessment["assessment_id"],
                    simulation_id,
                    assessment["incident_id"],
                    int(assessment.get("step", 0)),
                    assessment["overall_severity"],
                    json.dumps(assessment),
                    assessment.get("created_at", _utc_now()),
                ),
            )

    def save_recommendation(self, simulation_id: str, rec: dict[str, Any]) -> None:
        now = _utc_now()
        with self._connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO emergency_recommendations (
                    action_id, simulation_id, incident_id, region_id, priority,
                    recommended_action, reason, supporting_evidence_json,
                    expected_benefit, potential_consequence_if_delayed, status,
                    updated_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec["action_id"],
                    simulation_id,
                    rec["incident_id"],
                    rec["region_id"],
                    rec["priority"],
                    rec["recommended_action"],
                    rec["reason"],
                    json.dumps(rec.get("supporting_evidence", {})),
                    rec["expected_benefit"],
                    rec["potential_consequence_if_delayed"],
                    rec.get("status", "proposed"),
                    rec.get("updated_by"),
                    rec.get("created_at", now),
                    now,
                ),
            )

    def save_evaluation(self, result: dict[str, Any]) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO evaluations (
                    evaluation_id, scenario_name, seed, steps,
                    baseline_json, optimised_json, comparison_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result["evaluation_id"],
                    result["scenario_name"],
                    int(result["seed"]),
                    int(result["steps"]),
                    json.dumps(result["baseline"]),
                    json.dumps(result["optimised"]),
                    json.dumps(result["comparison"]),
                    result.get("created_at", _utc_now()),
                ),
            )

    def list_evaluations(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM evaluations ORDER BY created_at DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        return [
            {
                "evaluation_id": r["evaluation_id"],
                "scenario_name": r["scenario_name"],
                "seed": r["seed"],
                "steps": r["steps"],
                "baseline": json.loads(r["baseline_json"]),
                "optimised": json.loads(r["optimised_json"]),
                "comparison": json.loads(r["comparison_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def reset_simulation_records(self, simulation_id: str) -> None:
        with self._connection() as conn:
            conn.execute("DELETE FROM simulation_metrics WHERE simulation_id = ?", (simulation_id,))
            conn.execute("DELETE FROM alerts WHERE simulation_id = ?", (simulation_id,))
            conn.execute("DELETE FROM dispatch_plans WHERE simulation_id = ?", (simulation_id,))
            conn.execute("DELETE FROM regional_impacts WHERE simulation_id = ?", (simulation_id,))
            conn.execute("DELETE FROM emergency_recommendations WHERE simulation_id = ?", (simulation_id,))
            conn.execute("DELETE FROM fire_stations WHERE simulation_id = ?", (simulation_id,))
            conn.execute("DELETE FROM firefighters WHERE simulation_id = ?", (simulation_id,))
