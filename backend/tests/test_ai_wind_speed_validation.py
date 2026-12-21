"""Focused tests for AI wind-speed validation and InvalidJSONError classification."""

from __future__ import annotations

import math
import unittest
from unittest.mock import Mock, patch

import requests

from backend.services.ai_client import AIServiceClient
from backend.services.orchestrator import SimulationSession


class TestAIWindSpeedValidation(unittest.TestCase):
    VALID_CASES = (0.0, 9.5, 50.0)
    INVALID_CASES = (-1.0, -5.0, float("nan"), float("inf"), float("-inf"))

    def test_valid_wind_speeds_accepted_and_used_in_payloads(self):
        for speed in self.VALID_CASES:
            with self.subTest(wind_speed=speed):
                session = SimulationSession(
                    f"WS-OK-{speed}",
                    wind_speed=speed,
                    wind_direction_degrees=80.0,
                )
                unit = session.firefighter_agent.get_all_units()[0]

                validated = session._validated_ai_wind_speed()
                self.assertIsInstance(validated, float)
                self.assertTrue(math.isfinite(validated))
                self.assertEqual(validated, speed)

                exp_payload = session.build_ai_exposure_request(unit, None)
                imp_payload = session.build_ai_impact_request(None)

                self.assertEqual(exp_payload["wind"]["wind_speed_mps"], speed)
                self.assertEqual(imp_payload["environment"]["wind"]["wind_speed_mps"], speed)
                # P0 wind-direction conversion preserved
                self.assertAlmostEqual(
                    exp_payload["wind"]["wind_direction_deg"], 260.0, places=6
                )
                self.assertAlmostEqual(
                    imp_payload["environment"]["wind"]["wind_direction_deg"], 260.0, places=6
                )
                # Original session state preserved
                self.assertEqual(session.wind_speed, speed)

    def test_invalid_wind_speeds_raise_value_error_in_helper_and_builders(self):
        for bad in self.INVALID_CASES:
            with self.subTest(wind_speed=bad):
                session = SimulationSession(
                    f"WS-BAD-{bad}",
                    wind_speed=bad,
                    wind_direction_degrees=80.0,
                )
                unit = session.firefighter_agent.get_all_units()[0]

                with self.assertRaises(ValueError):
                    session._validated_ai_wind_speed()
                with self.assertRaises(ValueError):
                    session.build_ai_exposure_request(unit, None)
                with self.assertRaises(ValueError):
                    session.build_ai_impact_request(None)

                # Original session value must not be clamped or sanitized
                if math.isnan(bad):
                    self.assertTrue(math.isnan(session.wind_speed))
                else:
                    self.assertEqual(session.wind_speed, bad)


class TestAIClientInvalidJSONSerialization(unittest.TestCase):
    def setUp(self):
        self.client = AIServiceClient(
            base_url="http://127.0.0.1:8001",
            timeout_seconds=1.0,
        )

    @patch("backend.services.ai_client.requests.post")
    def test_assessment_invalid_json_error_is_invalid_input(self, mock_post):
        mock_post.side_effect = requests.exceptions.InvalidJSONError(
            "Out of range float values are not JSON compliant: nan"
        )

        exp = self.client.assess_exposure({"wind": {"wind_speed_mps": float("nan")}})
        imp = self.client.assess_impact({"environment": {"wind": {"wind_speed_mps": float("inf")}}})

        for res in (exp, imp):
            self.assertFalse(res["available"])
            self.assertEqual(res["status"], "invalid_input")
            self.assertNotEqual(res["status"], "unavailable")
            self.assertIsNone(res["assessment"])
            self.assertIn("JSON", res["error"])

    @patch("backend.services.ai_client.requests.post")
    def test_predict_risk_invalid_json_error_is_invalid_input(self, mock_post):
        mock_post.side_effect = requests.exceptions.InvalidJSONError(
            "Out of range float values are not JSON compliant: inf"
        )

        res = self.client.predict_risk(
            simulation_id="SIM-JSON",
            prediction_step=0,
            cells=[{"row": 0, "col": 0, "fire_state": "unburned"}],
        )
        self.assertFalse(res["available"])
        self.assertEqual(res["status"], "invalid_input")
        self.assertNotEqual(res["status"], "unavailable")
        self.assertIsNone(res["predictions"])
        self.assertIn("JSON", res["error"])
        self.assertEqual(mock_post.call_args.args[0], "http://127.0.0.1:8001/predict/risk")

    @patch("backend.services.ai_client.requests.post")
    def test_connection_error_remains_unavailable(self, mock_post):
        mock_post.side_effect = requests.ConnectionError("refused")

        res = self.client.assess_exposure({"firefighter_id": "FF-01"})
        self.assertFalse(res["available"])
        self.assertEqual(res["status"], "unavailable")
        self.assertIsNone(res["assessment"])

    @patch("backend.services.ai_client.requests.post")
    def test_timeout_remains_timeout(self, mock_post):
        mock_post.side_effect = requests.Timeout("timed out")

        res = self.client.assess_impact({"incident_id": "INC-1"})
        self.assertFalse(res["available"])
        self.assertEqual(res["status"], "timeout")
        self.assertIsNone(res["assessment"])

    @patch("backend.services.ai_client.requests.post")
    def test_http_422_and_500_remain_error(self, mock_post):
        for code in (422, 500):
            with self.subTest(status_code=code):
                mock_resp = Mock()
                mock_resp.status_code = code
                mock_post.return_value = mock_resp

                res = self.client.assess_exposure({"firefighter_id": "FF-01"})
                self.assertFalse(res["available"])
                self.assertEqual(res["status"], "error")
                self.assertEqual(res["error"], f"AI service HTTP {code}")
                self.assertIsNone(res["assessment"])


if __name__ == "__main__":
    unittest.main()
