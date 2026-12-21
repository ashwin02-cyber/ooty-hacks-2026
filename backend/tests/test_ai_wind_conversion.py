"""Focused regression tests for backend TOWARD -> AI FROM wind conversion."""

from __future__ import annotations

import math
import unittest

from backend.services.orchestrator import SimulationSession


class TestAIWindConversion(unittest.TestCase):
    CASES = (
        (0.0, 180.0),
        (80.0, 260.0),
        (180.0, 0.0),
        (270.0, 90.0),
        (359.9, 179.9),
        (360.0, 180.0),
    )

    def test_helper_and_payload_builders_convert_and_preserve_state(self):
        for toward_deg, expected_from_deg in self.CASES:
            with self.subTest(toward_deg=toward_deg):
                session = SimulationSession(
                    f"WIND-{toward_deg}",
                    wind_direction_degrees=toward_deg,
                )
                unit = session.firefighter_agent.get_all_units()[0]

                converted = session._to_ai_wind_from_deg()
                self.assertTrue(math.isfinite(converted))
                self.assertGreaterEqual(converted, 0.0)
                self.assertLess(converted, 360.0)
                self.assertAlmostEqual(converted, expected_from_deg, places=6)

                exposure_payload = session.build_ai_exposure_request(unit, None)
                impact_payload = session.build_ai_impact_request(None)

                self.assertAlmostEqual(
                    exposure_payload["wind"]["wind_direction_deg"],
                    expected_from_deg,
                    places=6,
                )
                self.assertAlmostEqual(
                    impact_payload["environment"]["wind"]["wind_direction_deg"],
                    expected_from_deg,
                    places=6,
                )

                # Backend state must remain untouched
                self.assertEqual(session.wind_direction_degrees, toward_deg)

    def test_physical_wind_vectors_agree_between_backend_and_ai(self):
        for toward_deg, expected_from_deg in self.CASES:
            with self.subTest(toward_deg=toward_deg):
                session = SimulationSession(
                    f"VEC-{toward_deg}",
                    wind_direction_degrees=toward_deg,
                )
                be_rad = math.radians(toward_deg % 360.0)
                be_vec = (-math.cos(be_rad), math.sin(be_rad))

                ai_from_deg = session._to_ai_wind_from_deg()
                self.assertAlmostEqual(ai_from_deg, expected_from_deg, places=6)
                ai_rad = math.radians(ai_from_deg)
                ai_vec = (math.cos(ai_rad), -math.sin(ai_rad))

                dot = be_vec[0] * ai_vec[0] + be_vec[1] * ai_vec[1]
                self.assertAlmostEqual(dot, 1.0, places=6)

    def test_non_finite_wind_direction_raises_value_error(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            session = SimulationSession("WIND-BAD", wind_direction_degrees=bad)
            with self.assertRaises(ValueError):
                session._to_ai_wind_from_deg()


if __name__ == "__main__":
    unittest.main()
