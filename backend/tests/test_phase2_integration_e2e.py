"""
Phase 2 Backend <-> AI Service Integration & End-to-End Tests.

Uses the real AI-service Pydantic schemas and deterministic exposure/impact
engines behind an isolated HTTP mock transport so no external servers or shared
databases are touched, while validating exact wire serialization, identity
echoes, V5 strict asset completeness, MetaInfo validation, and full failure
resilience.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
AI_DIR = REPO_ROOT / "ai-service"
if str(AI_DIR) not in sys.path:
    sys.path.insert(0, str(AI_DIR))

from engines.exposure_engine import FirefighterExposureEngine  # noqa: E402
from engines.impact_engine import RegionalImpactEngine as AIRegionalImpactEngine  # noqa: E402
from schemas.fire_assessment import (  # noqa: E402
    FirefighterExposureRequest,
    RegionalImpactRequest,
)
from schemas.responses import ApiSuccessResponse, MetaInfo  # noqa: E402

from backend.db.fireline_db import FirelineDatabase  # noqa: E402
from backend.services.ai_client import AIServiceClient  # noqa: E402
from backend.services.orchestrator import SimulationOrchestrator  # noqa: E402


def _make_real_ai_post_router(recorded_calls: list[tuple[str, dict]]):
    exp_engine = FirefighterExposureEngine()
    imp_engine = AIRegionalImpactEngine()

    def fake_post(url: str, json: dict, timeout: float):
        recorded_calls.append((url, json))
        resp = Mock()
        resp.status_code = 200

        if url.endswith("/api/fire/exposure/assess"):
            req = FirefighterExposureRequest.model_validate(json)
            data = exp_engine.assess(req).model_dump(mode="json")
            envelope = ApiSuccessResponse(
                ok=True,
                data=data,
                meta=MetaInfo(
                    model="firefighter-exposure-heuristic-v1",
                    device="cpu",
                    processing_time_ms=0.5,
                ),
            ).model_dump(mode="json")
            resp.json.return_value = envelope
            return resp

        if url.endswith("/api/fire/impact/assess"):
            req = RegionalImpactRequest.model_validate(json)
            data = imp_engine.assess(req).model_dump(mode="json")
            envelope = ApiSuccessResponse(
                ok=True,
                data=data,
                meta=MetaInfo(
                    model="regional-impact-evidence-v1",
                    device="cpu",
                    processing_time_ms=0.7,
                ),
            ).model_dump(mode="json")
            resp.json.return_value = envelope
            return resp

        resp.status_code = 404
        resp.json.return_value = {"ok": False, "error": {"code": "NOT_FOUND", "message": url}}
        return resp

    return fake_post


class TestPhase2IntegrationAndE2E(unittest.TestCase):
    def _new_orchestrator(self, tmp: str) -> SimulationOrchestrator:
        db = FirelineDatabase(Path(tmp) / "phase2_e2e.db")
        ai_client = AIServiceClient(base_url="http://127.0.0.1:8001", timeout_seconds=2.0)
        return SimulationOrchestrator(db=db, ai_client=ai_client)

    def test_full_e2e_step_with_real_ai_engines_and_frontend_contract(self):
        recorded: list[tuple[str, dict]] = []
        with tempfile.TemporaryDirectory() as tmp:
            orch = self._new_orchestrator(tmp)
            with patch(
                "backend.services.ai_client.requests.post",
                side_effect=_make_real_ai_post_router(recorded),
            ):
                created = orch.create_simulation(
                    "SIM-P2-E2E",
                    seed=42,
                    wind_speed=9.5,
                    wind_direction_degrees=80.0,
                )
                self.assertEqual(created["status"], "created")
                self.assertEqual(created["grid"]["total_cells"], 4096)

                orch.start_simulation("SIM-P2-E2E")
                step_res = orch.advance_step("SIM-P2-E2E", auto_respond=True)

            # Exactly 1 impact + 4 exposure requests transmitted
            impact_calls = [c for c in recorded if c[0].endswith("/api/fire/impact/assess")]
            exposure_calls = [c for c in recorded if c[0].endswith("/api/fire/exposure/assess")]
            self.assertEqual(len(impact_calls), 1)
            self.assertEqual(len(exposure_calls), 4)

            # Identity & P0 wind conversion transmitted accurately
            _, imp_payload = impact_calls[0]
            self.assertEqual(imp_payload["incident_id"], "SIM-P2-E2E")
            self.assertEqual(imp_payload["simulation_step"], 1)
            self.assertAlmostEqual(
                imp_payload["environment"]["wind"]["wind_direction_deg"], 260.0, places=6
            )

            seen_units = set()
            for _, exp_payload in exposure_calls:
                self.assertEqual(exp_payload["incident_id"], "SIM-P2-E2E")
                self.assertEqual(exp_payload["simulation_step"], 1)
                self.assertAlmostEqual(
                    exp_payload["wind"]["wind_direction_deg"], 260.0, places=6
                )
                seen_units.add(exp_payload["firefighter_id"])
            self.assertEqual(seen_units, {"FF-01", "FF-02", "FF-03", "FF-04"})

            # Frontend-consumable step response & V5 strict validation passed
            self.assertEqual(step_res["current_step"], 1)
            self.assertEqual(step_res["elapsed_minutes"], 10)
            ai_a = step_res["ai_assessments"]
            self.assertEqual(
                ai_a["status"], {"exposure": "available", "impact": "available"}
            )
            self.assertEqual(len(ai_a["exposure"]), 4)
            for uid, env in ai_a["exposure"].items():
                self.assertTrue(env["available"], uid)
                self.assertEqual(env["status"], "ok", uid)
                self.assertEqual(env["assessment"]["score_type"], "HEURISTIC_RULE_BASED")
                self.assertIs(env["assessment"]["is_calibrated_probability"], False)

            imp_env = ai_a["regional_impact"]
            self.assertTrue(imp_env["available"])
            self.assertEqual(imp_env["status"], "ok")
            self.assertEqual(imp_env["assessment"]["assessment_completeness"], "INCOMPLETE")
            self.assertIn("regional_asset_data", imp_env["assessment"]["missing_data"])
            self.assertIn("verified_regional_asset_data", imp_env["assessment"]["missing_data"])
            for reg in imp_env["assessment"]["region_assessments"]:
                self.assertIs(reg["asset_assessment_complete"], False)
                self.assertIn("DEMO_ASSET_METADATA_UNVERIFIED", reg["reason_codes"])

            # Authoritative grid remains 64x64 and backend impact/alerts/recs intact
            grid = orch.get_grid_snapshot("SIM-P2-E2E")
            self.assertEqual(len(grid["cells"]), 4096)
            session = orch._get("SIM-P2-E2E")
            self.assertGreaterEqual(len(session.impact_engine.list_recommendations()), 1)

    def test_e2e_ai_offline_timeout_and_invalid_keep_ops_running(self):
        scenarios = [
            ("offline", requests.ConnectionError("down"), "unavailable", "unavailable"),
            ("timeout", requests.Timeout("slow"), "timeout", "unavailable"),
        ]
        for label, exc, exp_item_status, exp_agg_status in scenarios:
            with self.subTest(scenario=label):
                with tempfile.TemporaryDirectory() as tmp:
                    orch = self._new_orchestrator(tmp)
                    orch.create_simulation(f"SIM-{label}", seed=42)
                    orch.start_simulation(f"SIM-{label}")
                    with patch("backend.services.ai_client.requests.post", side_effect=exc):
                        step_res = orch.advance_step(f"SIM-{label}", auto_respond=True)

                    self.assertEqual(step_res["current_step"], 1)
                    self.assertEqual(step_res["ai_assessments"]["status"]["exposure"], exp_agg_status)
                    self.assertEqual(step_res["ai_assessments"]["status"]["impact"], exp_agg_status)
                    self.assertEqual(step_res["ai_assessments"]["regional_impact"]["status"], exp_item_status)
                    for env in step_res["ai_assessments"]["exposure"].values():
                        self.assertFalse(env["available"])
                        self.assertEqual(env["status"], exp_item_status)
                        self.assertIsNone(env["assessment"])

                    # Alerts, dispatch approval, and backend recommendations remain operational
                    session = orch._get(f"SIM-{label}")
                    self.assertGreaterEqual(len(session.alert_dispatch.list_alerts()), 1)
                    plan = session.alert_dispatch.create_dispatch_plan(
                        incident_id=f"INC-SIM-{label}",
                        incident_row=30,
                        incident_col=24,
                        personnel_required=5,
                    )
                    approved = session.alert_dispatch.approve_dispatch_plan(
                        plan["dispatch_id"], approved_by="cmd", decision="approve"
                    )
                    self.assertEqual(approved["approval_status"], "approved")
                    self.assertEqual(approved["personnel_assigned"], 5)
                    self.assertGreaterEqual(len(session.impact_engine.list_recommendations()), 1)

        # Invalid AI response scenario (never treated as LOW risk)
        with tempfile.TemporaryDirectory() as tmp:
            orch = self._new_orchestrator(tmp)
            orch.create_simulation("SIM-BAD-AI", seed=42)
            orch.start_simulation("SIM-BAD-AI")
            bad_resp = Mock()
            bad_resp.status_code = 200
            bad_resp.json.return_value = {"ok": True, "data": {"unexpected": 1}, "meta": {}}
            with patch("backend.services.ai_client.requests.post", return_value=bad_resp):
                step_res = orch.advance_step("SIM-BAD-AI")

            self.assertEqual(step_res["current_step"], 1)
            self.assertEqual(step_res["ai_assessments"]["status"]["exposure"], "error")
            self.assertEqual(step_res["ai_assessments"]["status"]["impact"], "error")
            self.assertEqual(step_res["ai_assessments"]["regional_impact"]["status"], "invalid_output")
            for env in step_res["ai_assessments"]["exposure"].values():
                self.assertEqual(env["status"], "invalid_output")
                self.assertIsNone(env["assessment"])

    def test_e2e_no_threatened_cells_empty_list_semantics(self):
        recorded: list[tuple[str, dict]] = []
        with tempfile.TemporaryDirectory() as tmp:
            orch = self._new_orchestrator(tmp)
            # No ignition -> zero burning cells and zero threatened cells
            orch.create_simulation("SIM-CALM", seed=42, initial_ignition=None)
            orch.start_simulation("SIM-CALM")
            with patch(
                "backend.services.ai_client.requests.post",
                side_effect=_make_real_ai_post_router(recorded),
            ):
                step_res = orch.advance_step("SIM-CALM", auto_respond=False)

            _, imp_payload = next(c for c in recorded if c[0].endswith("/api/fire/impact/assess"))
            # Valid risk grid with zero cells >= threshold sends [] (NOT None)
            self.assertEqual(imp_payload["predicted_threatened_cells"], [])
            imp_data = step_res["ai_assessments"]["regional_impact"]["assessment"]
            self.assertEqual(imp_data["predicted_threat_status"], "EMPTY")
            self.assertEqual(imp_data["predicted_threatened_cells_count"], 0)
            for reg in imp_data["region_assessments"]:
                self.assertEqual(reg["exposure_classification"], "NONE")


if __name__ == "__main__":
    unittest.main()
