"""Tests for backend AI assessment adapter and full Pydantic response validation."""

from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from backend.db.fireline_db import FirelineDatabase
from backend.services.ai_client import AIServiceClient
from backend.services.orchestrator import SimulationOrchestrator


def _valid_exposure_request(**overrides):
    req = {
        "incident_id": "TEST-01",
        "simulation_step": 2,
        "firefighter_id": "FF-01",
        "station_id": "STN-NORTH",
        "firefighter_row": 10,
        "firefighter_col": 12,
    }
    req.update(overrides)
    return req


def _valid_exposure_data(**overrides):
    data = {
        "incident_id": "TEST-01",
        "simulation_step": 2,
        "firefighter_id": "FF-01",
        "station_id": "STN-NORTH",
        "firefighter_row": 10,
        "firefighter_col": 12,
        "firefighter_cell_state": "UNBURNED",
        "in_active_fire": False,
        "in_burned_cell": False,
        "nearest_active_fire_distance_m": 200.0,
        "nearest_active_fire_cell": [10, 14],
        "predicted_threat_status": "AVAILABLE",
        "intersects_predicted_threat": True,
        "wind_speed_mps": 9.5,
        "wind_direction_deg": 260.0,
        "wind_alignment": 0.72,
        "is_downwind_of_fire": True,
        "exposure_severity": "HIGH",
        "heuristic_score": 0.75,
        "score_type": "HEURISTIC_RULE_BASED",
        "is_calibrated_probability": False,
        "reason_codes": ["WITHIN_HIGH_PERIMETER", "INTERSECTS_PREDICTED_THREAT"],
        "recommended_precaution": "Maintain defensive buffer.",
        "assessment_completeness": "COMPLETE",
        "missing_data": [],
        "limitations": ["Rule-based heuristic score."],
    }
    data.update(overrides)
    return data


def _valid_impact_request(**overrides):
    req = {
        "incident_id": "TEST-01",
        "simulation_step": 2,
        "regions": [
            {
                "region_id": "ZONE-A",
                "region_type": "RESIDENTIAL",
                "cells": [(10, 10), (10, 11)],
            }
        ],
    }
    req.update(overrides)
    return req


def _valid_region_item(**overrides):
    item = {
        "region_id": "ZONE-A",
        "region_type": "RESIDENTIAL",
        "total_cells": 2,
        "already_affected_cells_count": 1,
        "burning_cells_count": 1,
        "burned_cells_count": 0,
        "already_affected_area_ha": 1.0,
        "currently_threatened_cells_count": 1,
        "currently_threatened_area_ha": 1.0,
        "unclassified_cells_count": 0,
        "unthreatened_cells_count": 0,
        "exposure_classification": "PARTIALLY_AFFECTED",
        "asset_assessment_complete": False,
        "supporting_evidence": ["1 cell(s) are currently BURNING."],
        "reason_codes": ["REGION_OVERLAPS_BURNING_CELLS", "DEMO_ASSET_METADATA_UNVERIFIED"],
    }
    item.update(overrides)
    return item


def _valid_impact_data(**overrides):
    data = {
        "incident_id": "TEST-01",
        "simulation_step": 2,
        "grid_burning_cells_count": 1,
        "grid_burned_cells_count": 0,
        "grid_affected_area_ha": 1.0,
        "predicted_threat_status": "AVAILABLE",
        "predicted_threatened_cells_count": 1,
        "region_assessments": [_valid_region_item()],
        "assessment_completeness": "INCOMPLETE",
        "missing_data": ["regional_asset_data", "verified_regional_asset_data"],
        "limitations": ["Demo metadata does not qualify as verified real-world asset data."],
    }
    data.update(overrides)
    return data


def _mock_response(data, meta=None, status_code=200):
    mock_response = Mock()
    mock_response.status_code = status_code
    mock_response.json.return_value = {
        "ok": True,
        "data": data,
        "meta": {} if meta is None else meta,
    }
    return mock_response


class TestAIAssessmentAdapter(unittest.TestCase):

    def setUp(self):
        self.client = AIServiceClient(
            base_url="http://127.0.0.1:8001",
            timeout_seconds=1.0,
        )

    @patch("backend.services.ai_client.requests.post")
    def test_exposure_success(self, mock_post):
        mock_post.return_value = _mock_response(_valid_exposure_data())

        result = self.client.assess_exposure(_valid_exposure_request())

        self.assertTrue(result["available"])
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["assessment"]["heuristic_score"], 0.75)
        self.assertEqual(
            mock_post.call_args.args[0],
            "http://127.0.0.1:8001/api/fire/exposure/assess",
        )

    @patch("backend.services.ai_client.requests.post")
    def test_impact_success(self, mock_post):
        mock_post.return_value = _mock_response(_valid_impact_data())

        result = self.client.assess_impact(_valid_impact_request())

        self.assertTrue(result["available"])
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["assessment"]["region_assessments"]), 1)
        self.assertEqual(
            mock_post.call_args.args[0],
            "http://127.0.0.1:8001/api/fire/impact/assess",
        )

    @patch("backend.services.ai_client.requests.post")
    def test_timeout(self, mock_post):
        mock_post.side_effect = requests.Timeout()

        exposure = self.client.assess_exposure(_valid_exposure_request())
        impact = self.client.assess_impact(_valid_impact_request())

        self.assertFalse(exposure["available"])
        self.assertEqual(exposure["status"], "timeout")
        self.assertFalse(impact["available"])
        self.assertEqual(impact["status"], "timeout")

    @patch("backend.services.ai_client.requests.post")
    def test_service_unavailable(self, mock_post):
        mock_post.side_effect = requests.ConnectionError("offline")

        result = self.client.assess_exposure(_valid_exposure_request())

        self.assertFalse(result["available"])
        self.assertEqual(result["status"], "unavailable")

    @patch("backend.services.ai_client.requests.post")
    def test_invalid_exposure_score(self, mock_post):
        mock_post.return_value = _mock_response(_valid_exposure_data(heuristic_score=1.5))

        result = self.client.assess_exposure(_valid_exposure_request())

        self.assertFalse(result["available"])
        self.assertEqual(result["status"], "invalid_output")

    @patch("backend.services.ai_client.requests.post")
    def test_invalid_exposure_missing_and_enum_and_type(self, mock_post):
        bad_cases = [
            ("missing_field", {k: v for k, v in _valid_exposure_data().items() if k != "exposure_severity"}),
            ("bad_severity_enum", _valid_exposure_data(exposure_severity="EXTREME")),
            ("bad_cell_state", _valid_exposure_data(firefighter_cell_state="NON_FUEL")),
            ("bad_score_type", _valid_exposure_data(score_type="ML_MODEL")),
            ("calibrated_true", _valid_exposure_data(is_calibrated_probability=True)),
            ("bad_bool_type", _valid_exposure_data(in_active_fire="yes")),
            ("bad_wind_dir_range", _valid_exposure_data(wind_direction_deg=360.0)),
            ("bad_wind_align_range", _valid_exposure_data(wind_alignment=1.5)),
            ("bad_distance_neg", _valid_exposure_data(nearest_active_fire_distance_m=-1.0)),
            ("bad_completeness", _valid_exposure_data(assessment_completeness="UNKNOWN")),
            ("mismatched_incident_id", _valid_exposure_data(incident_id="OTHER-INC")),
            ("mismatched_step", _valid_exposure_data(simulation_step=99)),
            ("mismatched_firefighter_id", _valid_exposure_data(firefighter_id="FF-99")),
            ("mismatched_station_id", _valid_exposure_data(station_id="STN-WRONG")),
        ]
        for label, bad_data in bad_cases:
            with self.subTest(case=label):
                mock_post.return_value = _mock_response(bad_data)
                result = self.client.assess_exposure(_valid_exposure_request())
                self.assertFalse(result["available"], label)
                self.assertEqual(result["status"], "invalid_output", label)
                self.assertIsNone(result["assessment"], label)

    @patch("backend.services.ai_client.requests.post")
    def test_invalid_impact_response(self, mock_post):
        mock_post.return_value = _mock_response({})

        result = self.client.assess_impact(_valid_impact_request())

        self.assertFalse(result["available"])
        self.assertEqual(result["status"], "invalid_output")

    @patch("backend.services.ai_client.requests.post")
    def test_invalid_impact_nested_and_identity_mismatches(self, mock_post):
        bad_cases = [
            ("mismatched_incident_id", _valid_impact_data(incident_id="OTHER")),
            ("mismatched_step", _valid_impact_data(simulation_step=7)),
            ("bad_area_neg", _valid_impact_data(grid_affected_area_ha=-0.5)),
            ("bad_completeness", _valid_impact_data(assessment_completeness="PARTIAL")),
            ("missing_region_field", _valid_impact_data(region_assessments=[{k: v for k, v in _valid_region_item().items() if k != "exposure_classification"}])),
            ("bad_region_class_enum", _valid_impact_data(region_assessments=[_valid_region_item(exposure_classification="SEVERE")])),
            ("bad_region_type_enum", _valid_impact_data(region_assessments=[_valid_region_item(region_type="FOREST")])),
            ("mismatched_region_id", _valid_impact_data(region_assessments=[_valid_region_item(region_id="ZONE-WRONG")])),
            ("mismatched_region_type", _valid_impact_data(region_assessments=[_valid_region_item(region_type="INFRASTRUCTURE")])),
            ("inconsistent_affected_sum", _valid_impact_data(region_assessments=[_valid_region_item(burning_cells_count=0, burned_cells_count=0, already_affected_cells_count=1)])),
            ("inconsistent_total_cells", _valid_impact_data(region_assessments=[_valid_region_item(total_cells=10)])),
            ("bad_asset_flag_type", _valid_impact_data(region_assessments=[_valid_region_item(asset_assessment_complete="false")])),
            ("non_dict_region_item", _valid_impact_data(region_assessments=["bad"])),
        ]
        for label, bad_data in bad_cases:
            with self.subTest(case=label):
                mock_post.return_value = _mock_response(copy.deepcopy(bad_data))
                result = self.client.assess_impact(_valid_impact_request())
                self.assertFalse(result["available"], label)
                self.assertEqual(result["status"], "invalid_output", label)
                self.assertIsNone(result["assessment"], label)

    @patch("backend.services.ai_client.requests.post")
    def test_malformed_json_and_envelope_return_invalid_output(self, mock_post):
        bad_json_resp = Mock()
        bad_json_resp.status_code = 200
        bad_json_resp.json.side_effect = ValueError("Expecting value")
        mock_post.return_value = bad_json_resp

        res_json = self.client.assess_exposure(_valid_exposure_request())
        self.assertFalse(res_json["available"])
        self.assertEqual(res_json["status"], "invalid_output")

        bad_meta_resp = _mock_response(_valid_exposure_data(), meta="not-a-dict")
        mock_post.return_value = bad_meta_resp
        res_meta = self.client.assess_exposure(_valid_exposure_request())
        self.assertFalse(res_meta["available"])
        self.assertEqual(res_meta["status"], "invalid_output")

    @patch("backend.services.ai_client.requests.post")
    def test_meta_info_contract_validation(self, mock_post):
        # Valid MetaInfo payloads (including optional/nullable fields matching MetaInfo defaults)
        valid_metas = [
            {"model": "firefighter-exposure-heuristic-v1", "device": "cpu", "processing_time_ms": 1.25},
            {"model": None, "device": None, "processing_time_ms": 0.0},
            {},  # all fields have defaults in MetaInfo: None, None, 0.0
            {"processing_time_ms": 5},  # int accepted as float
        ]
        for meta in valid_metas:
            with self.subTest(valid_meta=meta):
                mock_post.return_value = _mock_response(_valid_exposure_data(), meta=meta)
                res = self.client.assess_exposure(_valid_exposure_request())
                self.assertTrue(res["available"], meta)
                self.assertEqual(res["status"], "ok", meta)

        # Missing required top-level meta key
        no_meta = Mock()
        no_meta.status_code = 200
        no_meta.json.return_value = {"ok": True, "data": _valid_exposure_data()}
        mock_post.return_value = no_meta
        res_no_meta = self.client.assess_exposure(_valid_exposure_request())
        self.assertFalse(res_no_meta["available"])
        self.assertEqual(res_no_meta["status"], "invalid_output")

        # Invalid MetaInfo field types / non-finite values
        invalid_metas = [
            ("model_int", {"model": 123, "device": "cpu", "processing_time_ms": 1.0}),
            ("model_bool", {"model": True, "device": "cpu", "processing_time_ms": 1.0}),
            ("device_list", {"model": "m", "device": ["cpu"], "processing_time_ms": 1.0}),
            ("pt_none", {"model": "m", "device": "cpu", "processing_time_ms": None}),
            ("pt_str", {"model": "m", "device": "cpu", "processing_time_ms": "fast"}),
            ("pt_bool", {"model": "m", "device": "cpu", "processing_time_ms": True}),
            ("pt_nan", {"model": "m", "device": "cpu", "processing_time_ms": float("nan")}),
            ("pt_inf", {"model": "m", "device": "cpu", "processing_time_ms": float("inf")}),
        ]
        for label, bad_meta in invalid_metas:
            with self.subTest(invalid_meta=label):
                mock_post.return_value = _mock_response(_valid_exposure_data(), meta=bad_meta)
                res = self.client.assess_exposure(_valid_exposure_request())
                self.assertFalse(res["available"], label)
                self.assertEqual(res["status"], "invalid_output", label)
                self.assertIsNone(res["assessment"], label)

    @patch("backend.services.ai_client.requests.post")
    def test_simulation_continues_when_ai_responses_invalid(self, mock_post):
        mock_post.return_value = _mock_response({"bad": "payload"})

        with tempfile.TemporaryDirectory() as tmp:
            db = FirelineDatabase(Path(tmp) / "test.db")
            orch = SimulationOrchestrator(db=db, ai_client=self.client)
            orch.create_simulation("SIM-INV-AI", seed=42)
            orch.start_simulation("SIM-INV-AI")
            step_res = orch.advance_step("SIM-INV-AI")

            self.assertEqual(step_res["current_step"], 1)
            self.assertEqual(step_res["ai_assessments"]["status"]["exposure"], "error")
            self.assertEqual(step_res["ai_assessments"]["status"]["impact"], "error")
            self.assertEqual(step_res["ai_assessments"]["regional_impact"]["status"], "invalid_output")
            for exp_res in step_res["ai_assessments"]["exposure"].values():
                self.assertEqual(exp_res["status"], "invalid_output")
                self.assertFalse(exp_res["available"])


if __name__ == "__main__":
    unittest.main()
