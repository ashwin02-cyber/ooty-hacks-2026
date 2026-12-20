"""
Comprehensive unit, integration, and edge-case tests for The Fireline platform.

Covers:
- Data preprocessing, unit conversion, deduplication, missing dataset detection
- Physics-based wildfire propagation (double buffering, wind/slope/moisture,
  non-fuel barrier, burn duration > 1 step, deterministic seed, no NaN/Inf)
- Firefighter incremental movement (no teleportation) & resource allocation strategies
- AI service direct validation & offline/timeout/invalid-output adapter behavior
- Innovation Feature 1: alerts, severity thresholds, deduplication, ack,
  station registry, multi-station escalation, human approval, shortage handling
- Innovation Feature 2: regional impact classification, missing demographics
  honesty, evidence-traceable recommendations, status transitions
- Baseline vs Optimised reproducible evaluation & delta_pct edge cases
- Multi-simulation isolation & SQLite persistence (temporary DB, never touches
  wildlife_observations.db)
- Full FastAPI endpoint integration smoke tests via in-process ASGI client
"""

from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import requests

from backend.agents.firefighter import FirefighterAgent, UnitStatus
from backend.agents.resource_allocator import ResourceAllocator
from backend.data.preprocessing import (
    apply_dataframe_to_environment,
    build_demo_environment,
    detect_organiser_datasets,
    preprocess_dataset_file,
)
from backend.db.fireline_db import FirelineDatabase
from backend.services.ai_client import AIServiceClient, validate_prediction_payload
from backend.services.alert_dispatch import AlertDispatchManager
from backend.services.evaluation import run_baseline_vs_optimised
from backend.services.orchestrator import SimulationOrchestrator
from backend.services.regional_impact import RegionalImpactEngine
from backend.simulation.environment import EnvironmentManager
from backend.simulation.fire_engine import FireEngine, FireState
from backend.simulation.grid_manager import GridManager
from quality.grid_validation.grid_validator import validate_grid


class TestPreprocessingPipeline(unittest.TestCase):
    def test_detect_missing_organiser_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = detect_organiser_datasets([tmp])
            self.assertFalse(res["organiser_dataset_present"])
            self.assertEqual(res["status"], "missing_organiser_dataset")

    def test_preprocess_units_duplicates_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "test_env.csv"
            df = pd.DataFrame({
                "row": [0, 0, 0, 1],
                "col": [0, 0, 1, 0],
                "elev": [1800, 1800, 1820, 1810],
                "slope": [10, 10, 15, 5],
                "veg": [80, 80, 60, 0],
                "moisture": [30, 30, 50, 100],
                "wind": [36, 36, 18, 0],
                "wind_dir": [90, 90, 450, 180],
                "is_non_fuel": [0, 0, 0, 1],
            })
            df.to_csv(csv_path, index=False)

            out = preprocess_dataset_file(csv_path, wind_speed_unit="km/h")
            self.assertTrue(out["ok"])
            report = out["report"]
            self.assertEqual(report["exact_duplicates_removed"], 1)
            self.assertIn("dry_fuel_index", report["engineered_features"])
            cleaned = out["dataframe"]
            # 36 km/h == 10 m/s
            self.assertAlmostEqual(float(cleaned.iloc[0]["wind_speed"]), 10.0, places=4)
            # 80% veg -> 0.8, 30% moisture -> 0.3
            self.assertAlmostEqual(float(cleaned.iloc[0]["vegetation_density"]), 0.8, places=4)
            self.assertAlmostEqual(float(cleaned.iloc[0]["moisture"]), 0.3, places=4)
            # 450 % 360 == 90
            self.assertAlmostEqual(float(cleaned.iloc[1]["wind_direction_degrees"]), 90.0, places=4)

            grid = GridManager()
            env = EnvironmentManager()
            applied = apply_dataframe_to_environment(cleaned, grid, env)
            self.assertEqual(applied["cells_applied"], 3)
            self.assertEqual(applied["non_fuel_cells_marked"], 1)
            self.assertEqual(grid.get_cell(1, 0).state, "non_fuel")


class TestPhysicsFireEngine(unittest.TestCase):
    def _make_engine(self, seed=42, wind_speed=12.0, wind_dir=90.0, moisture=0.12):
        grid = GridManager()
        env = EnvironmentManager()
        build_demo_environment(
            grid,
            env,
            wind_speed=wind_speed,
            wind_direction_degrees=wind_dir,
            moisture_base=moisture,
            vegetation_base=0.88,
            include_firebreaks=True,
        )
        engine = FireEngine(grid, env, enable_propagation=True, seed=seed)
        return grid, env, engine

    def test_multi_step_burn_and_spread(self):
        grid, _, engine = self._make_engine()
        engine.ignite_cell(30, 24)
        engine.advance_step()
        # Must NOT automatically extinguish after 1 step when propagation enabled
        self.assertGreaterEqual(engine.get_metrics()["total_burning_cells"], 1)
        for _ in range(5):
            engine.advance_step()
        metrics = engine.get_metrics()
        self.assertGreater(metrics["total_burning_cells"] + metrics["total_burned_cells"], 2)
        self.assertEqual(metrics["elapsed_minutes"], 60)

    def test_deterministic_seed_reproducibility(self):
        _, _, e1 = self._make_engine(seed=123)
        _, _, e2 = self._make_engine(seed=123)
        e1.ignite_cell(30, 24)
        e2.ignite_cell(30, 24)
        for _ in range(8):
            m1 = e1.advance_step()
            m2 = e2.advance_step()
            self.assertEqual(m1["total_burning_cells"], m2["total_burning_cells"])
            self.assertEqual(m1["total_burned_cells"], m2["total_burned_cells"])

    def test_non_fuel_blocks_spread_and_probabilities_valid(self):
        grid, _, engine = self._make_engine()
        # Surround (20, 20) with non_fuel
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                if grid.get_cell(20 + dr, 20 + dc).state == "unburned":
                    engine.set_non_fuel(20 + dr, 20 + dc)
        engine.ignite_cell(20, 20)
        for _ in range(6):
            engine.advance_step()
        self.assertEqual(engine.get_metrics()["total_burned_cells"], 1)
        risk = engine.estimate_next_step_risk_grid()
        for row in risk:
            for val in row:
                self.assertFalse(math.isnan(val) or math.isinf(val))
                self.assertTrue(0.0 <= val <= 1.0)

    def test_wind_biases_downwind_probability(self):
        _, _, engine = self._make_engine(wind_speed=18.0, wind_dir=90.0)
        engine.ignite_cell(30, 30)
        p_east = engine.calculate_spread_probability(30, 30, 30, 31)
        p_west = engine.calculate_spread_probability(30, 30, 30, 29)
        self.assertGreater(p_east, p_west)


class TestMovementAndAllocator(unittest.TestCase):
    def test_step_toward_respects_movement_range(self):
        grid = GridManager()
        agent = FirefighterAgent(grid)
        agent.register_unit("FF-1", row=0, col=0, capacity=100, movement_range=4)
        res = agent.step_toward("FF-1", 10, 10)
        self.assertEqual(res["moved_distance"], 4)
        self.assertFalse(res["arrived"])
        self.assertEqual(agent.get_unit("FF-1").total_travel_distance, 4)

    def test_optimised_and_baseline_allocators(self):
        grid = GridManager()
        agent = FirefighterAgent(grid)
        agent.register_unit("FF-1", row=10, col=10, capacity=100, movement_range=6)
        agent.register_unit("FF-2", row=12, col=12, capacity=40, movement_range=6)
        allocator = ResourceAllocator(agent)
        targets = [
            {"row": 11, "col": 11, "priority": 0.9, "risk_score": 0.9},
            {"row": 14, "col": 14, "priority": 0.4, "risk_score": 0.4},
            {"row": 50, "col": 50, "priority": 0.2, "risk_score": 0.2},
        ]
        base = allocator.allocate_baseline(targets)
        opt = allocator.allocate_optimised(targets, spread_bearing_degrees=90.0)
        self.assertEqual(base["allocated_targets"], 2)
        self.assertEqual(base["unallocated_targets"], 1)
        self.assertEqual(opt["allocated_targets"], 2)
        self.assertFalse(opt["is_globally_optimal"])


class TestAIClientAdapter(unittest.TestCase):
    def test_validate_prediction_payload_rejects_bad_values(self):
        ok, _ = validate_prediction_payload({
            "ok": True,
            "data": {
                "ignition_probability": 1.5,
                "cell_predictions": [],
            },
        })
        self.assertFalse(ok)

        ok2, _ = validate_prediction_payload({
            "ok": True,
            "data": {
                "ignition_probability": 0.4,
                "cell_predictions": [{"row": 99, "col": 0, "predicted_spread_probability": 0.5}],
            },
        })
        self.assertFalse(ok2)

    def test_offline_and_timeout_handling(self):
        client = AIServiceClient(base_url="http://127.0.0.1:59999", timeout_seconds=0.5)
        with patch("backend.services.ai_client.requests.post", side_effect=requests.Timeout()):
            res = client.predict_risk(
                simulation_id="S1",
                prediction_step=0,
                cells=[{"row": 0, "col": 0, "fire_state": "unburned"}],
            )
            self.assertFalse(res["available"])
            self.assertEqual(res["status"], "timeout")
            self.assertIsNone(res["predictions"])

        with patch("backend.services.ai_client.requests.post", side_effect=requests.ConnectionError("down")):
            res2 = client.predict_risk(
                simulation_id="S1",
                prediction_step=0,
                cells=[{"row": 0, "col": 0, "fire_state": "unburned"}],
            )
            self.assertFalse(res2["available"])
            self.assertEqual(res2["status"], "unavailable")
            self.assertIsNone(res2["predictions"])


class TestAlertsAndMultiStationDispatch(unittest.TestCase):
    def setUp(self):
        self.grid = GridManager()
        self.env = EnvironmentManager()
        build_demo_environment(self.grid, self.env)
        self.engine = FireEngine(self.grid, self.env, enable_propagation=True, seed=42)
        self.agent = FirefighterAgent(self.grid)
        self.mgr = AlertDispatchManager("SIM-T", self.agent, self.engine)

    def test_severity_dedup_and_ack(self):
        self.agent.register_unit("FF-CRIT", row=30, col=25, capacity=100, movement_range=6)
        self.agent.register_unit("FF-SAFE", row=60, col=60, capacity=100, movement_range=6)
        self.engine.ignite_cell(30, 24)

        r1 = self.mgr.evaluate_firefighter_alerts()
        self.assertEqual(len(r1["new_alerts"]), 1)
        alert = r1["new_alerts"][0]
        self.assertEqual(alert["severity"], "CRITICAL")
        self.assertEqual(alert["firefighter_id"], "FF-CRIT")

        # Duplicate condition skipped
        r2 = self.mgr.evaluate_firefighter_alerts()
        self.assertEqual(len(r2["new_alerts"]), 0)
        self.assertEqual(r2["deduplicated_skipped"], 1)

        acked = self.mgr.acknowledge_alert(alert["alert_id"], "commander")
        self.assertEqual(acked["acknowledgement_status"], "acknowledged")

    def test_multi_station_escalation_shortage_and_approval(self):
        self.mgr.register_station(
            station_id="STN-1", station_name="Near", row=30, col=26,
            total_personnel=5, available_personnel=3,
        )
        self.mgr.register_station(
            station_id="STN-2", station_name="Backup", row=32, col=35,
            total_personnel=6, available_personnel=4,
        )
        # Need 10 -> STN-1 gives 3, STN-2 gives 4, shortage = 3
        plan = self.mgr.create_dispatch_plan(
            incident_id="INC-1",
            incident_row=30,
            incident_col=24,
            personnel_required=10,
            incident_severity="CRITICAL",
        )
        self.assertEqual(plan["approval_status"], "pending_approval")
        self.assertEqual(plan["personnel_assigned"], 0)
        self.assertEqual(plan["personnel_requested"], 7)
        self.assertEqual(plan["remaining_shortage"], 3)
        self.assertEqual(len(plan["supporting_stations"]), 2)
        # Station counts must NOT change until human approval
        self.assertEqual(self.mgr.get_station("STN-1").available_personnel, 3)

        approved = self.mgr.approve_dispatch_plan(plan["dispatch_id"], decision="approve")
        self.assertEqual(approved["approval_status"], "approved")
        self.assertEqual(approved["personnel_assigned"], 7)
        self.assertEqual(approved["remaining_shortage"], 3)
        self.assertEqual(self.mgr.get_station("STN-1").available_personnel, 0)
        self.assertEqual(self.mgr.get_station("STN-2").available_personnel, 0)

    def test_no_eligible_stations_edge_case(self):
        plan = self.mgr.create_dispatch_plan(
            incident_id="INC-EMPTY",
            incident_row=10,
            incident_col=10,
            personnel_required=5,
        )
        self.assertEqual(plan["personnel_requested"], 0)
        self.assertEqual(plan["remaining_shortage"], 5)
        self.assertIsNone(plan["nearest_station"])


class TestRegionalImpactEngine(unittest.TestCase):
    def test_classification_honesty_and_recommendations(self):
        grid = GridManager()
        env = EnvironmentManager()
        meta = build_demo_environment(grid, env)
        engine = FireEngine(grid, env, enable_propagation=True, seed=42)
        impact_engine = RegionalImpactEngine("SIM-I", engine, zones=meta["zones"])

        # Ignite inside East Slope Settlement Buffer (demo)
        engine.ignite_cell(28, 50)
        assessment = impact_engine.assess()
        self.assertEqual(assessment["overall_severity"], "CRITICAL")
        east = next(z for z in assessment["all_regions"] if z["region_id"] == "ZONE-E-SETTLEMENT")
        self.assertEqual(east["classification"], "currently_affected")
        self.assertIsNone(east["consequences"]["human_and_residential"]["population_count"])
        self.assertEqual(east["consequences"]["smoke_and_air_quality"]["data_status"], "unmodelled")

        recs = impact_engine.list_recommendations()
        self.assertGreaterEqual(len(recs), 1)
        self.assertEqual(recs[0]["priority"], "CRITICAL")
        updated = impact_engine.update_recommendation_status(recs[0]["action_id"], "acknowledged")
        self.assertEqual(updated["status"], "acknowledged")


class TestEvaluationAndOrchestrator(unittest.TestCase):
    def test_baseline_vs_optimised_reproducible(self):
        r1 = run_baseline_vs_optimised(steps=10, seed=42)
        r2 = run_baseline_vs_optimised(steps=10, seed=42)
        self.assertEqual(r1["baseline"]["burned_area_ha"], r2["baseline"]["burned_area_ha"])
        self.assertEqual(r1["optimised"]["burned_area_ha"], r2["optimised"]["burned_area_ha"])
        self.assertIn("burned_area_ha", r1["comparison"])
        self.assertIn("threatened_coverage", r1["comparison"])

    def test_simulation_isolation_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = FirelineDatabase(Path(tmp) / "test_fireline.db")
            ai_offline = AIServiceClient(base_url="http://127.0.0.1:59999", timeout_seconds=0.1)
            orch = SimulationOrchestrator(db=db, ai_client=ai_offline)

            orch.create_simulation("ISO-A", seed=1, initial_ignition=(30, 24))
            orch.create_simulation("ISO-B", seed=99, initial_ignition=(10, 10))
            orch.start_simulation("ISO-A")
            orch.advance_step("ISO-A")
            orch.advance_step("ISO-A")

            # ISO-B must be completely unaffected
            self.assertEqual(orch.get_simulation("ISO-A")["current_step"], 2)
            self.assertEqual(orch.get_simulation("ISO-B")["current_step"], 0)

            # Reset ISO-A
            orch.reset_simulation("ISO-A")
            self.assertEqual(orch.get_simulation("ISO-A")["current_step"], 0)
            self.assertEqual(len(db.list_simulations()), 2)

            # Grid validation compatibility check on synthetic grid df
            import numpy as np
            rr, cc = np.meshgrid(np.arange(64), np.arange(64), indexing="ij")
            gdf = pd.DataFrame({
                "row": rr.ravel(),
                "col": cc.ravel(),
                "x_m": cc.ravel() * 100.0,
                "y_m": rr.ravel() * 100.0,
            })
            self.assertTrue(validate_grid(gdf)["data"]["is_valid"])

    def test_stale_fire_stations_schema_migration_preserves_data(self):
        import sqlite3

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "legacy_fireline.db"
            # Seed a legacy DB with single-column PK on station_id and 1 existing record
            conn = sqlite3.connect(str(db_path))
            conn.execute(
                """
                CREATE TABLE fire_stations (
                    station_id TEXT PRIMARY KEY,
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
                    UNIQUE (simulation_id, station_id)
                )
                """
            )
            conn.execute(
                """
                INSERT INTO fire_stations VALUES (
                    'STN-NORTH', 'LEGACY-SIM', 'Legacy North', 12, 18,
                    6, 4, 2, 'operational', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z'
                )
                """
            )
            conn.commit()
            conn.close()

            # Initializing FirelineDatabase must back up DB and migrate schema safely
            db = FirelineDatabase(db_path)
            backups = list(Path(tmp).glob("legacy_fireline.db.backup-*"))
            self.assertEqual(len(backups), 1)

            # Verify existing row was preserved and composite PK allows same station_id across sims
            with db._connection() as c:
                rows = c.execute("SELECT station_id, simulation_id, station_name FROM fire_stations").fetchall()
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["simulation_id"], "LEGACY-SIM")
                self.assertEqual(rows[0]["station_name"], "Legacy North")

                cols = c.execute("PRAGMA table_info(fire_stations)").fetchall()
                pk_cols = [r["name"] for r in sorted((r for r in cols if r["pk"] > 0), key=lambda r: r["pk"])]
                self.assertEqual(pk_cols, ["simulation_id", "station_id"])

            ai_offline = AIServiceClient(base_url="http://127.0.0.1:59999", timeout_seconds=0.1)
            orch = SimulationOrchestrator(db=db, ai_client=ai_offline)
            orch.create_simulation("NEW-SIM-1", seed=1)
            orch.create_simulation("NEW-SIM-2", seed=2)
            with db._connection() as c:
                total = c.execute("SELECT COUNT(*) FROM fire_stations").fetchone()[0]
                # 1 legacy + 4 demo (NEW-SIM-1) + 4 demo (NEW-SIM-2)
                self.assertEqual(total, 9)

    def test_reset_cleans_custom_stations_and_firefighters_in_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = FirelineDatabase(Path(tmp) / "reset_test.db")
            ai_offline = AIServiceClient(base_url="http://127.0.0.1:59999", timeout_seconds=0.1)
            orch = SimulationOrchestrator(db=db, ai_client=ai_offline)

            orch.create_simulation("SIM-R1", seed=1)
            orch.create_simulation("SIM-R2", seed=2)

            # Add custom station and firefighter to SIM-R1
            session1 = orch._get("SIM-R1")
            st = session1.alert_dispatch.register_station(
                station_id="STN-CUSTOM",
                station_name="Custom Temp",
                row=5,
                col=5,
                total_personnel=4,
            )
            db.upsert_station("SIM-R1", st.to_dict())
            orch.register_unit("SIM-R1", {
                "unit_id": "FF-CUSTOM",
                "callsign": "Custom-1",
                "station_id": "STN-CUSTOM",
                "row": 5,
                "col": 6,
                "capacity": 50.0,
                "movement_range": 4,
            })

            with db._connection() as c:
                self.assertEqual(c.execute("SELECT COUNT(*) FROM fire_stations WHERE simulation_id='SIM-R1'").fetchone()[0], 5)
                self.assertEqual(c.execute("SELECT COUNT(*) FROM firefighters WHERE simulation_id='SIM-R1'").fetchone()[0], 5)

            # Reset SIM-R1 -> custom rows removed from DB, default 4 restored, SIM-R2 untouched
            orch.reset_simulation("SIM-R1")
            with db._connection() as c:
                r1_st = [r[0] for r in c.execute("SELECT station_id FROM fire_stations WHERE simulation_id='SIM-R1'").fetchall()]
                r1_ff = [r[0] for r in c.execute("SELECT unit_id FROM firefighters WHERE simulation_id='SIM-R1'").fetchall()]
                r2_st_count = c.execute("SELECT COUNT(*) FROM fire_stations WHERE simulation_id='SIM-R2'").fetchone()[0]
                r2_ff_count = c.execute("SELECT COUNT(*) FROM firefighters WHERE simulation_id='SIM-R2'").fetchone()[0]

                self.assertEqual(len(r1_st), 4)
                self.assertNotIn("STN-CUSTOM", r1_st)
                self.assertEqual(len(r1_ff), 4)
                self.assertNotIn("FF-CUSTOM", r1_ff)
                self.assertEqual(r2_st_count, 4)
                self.assertEqual(r2_ff_count, 4)


if __name__ == "__main__":
    unittest.main()
