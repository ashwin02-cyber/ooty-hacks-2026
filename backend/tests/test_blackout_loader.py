"""Tests for BLACKOUT organiser packet stream loader, schema checks, and SHA-256 provenance."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.services.blackout import (
    load_and_validate_packet_file,
    reconstruct_blackout_state,
)


def test_load_csv_packet_file_with_sha256_provenance(tmp_path: Path):
    csv_path = tmp_path / "CAL01.csv"
    csv_path.write_text(
        "packet_id,sensor_id,row,col,event_step,available_step,reported_state,confidence,temperature_c,humidity_pct\n"
        "P1,S1,20,20,0,0,burning,0.9,380,22\n"
        "P2,S1,20,21,1,4,burning,0.85,,\n"
        "BAD,S1,not-an-int,21,1,2,burning,0.8,,\n",
        encoding="utf-8",
    )
    packets, prov = load_and_validate_packet_file(csv_path, dataset_label="CAL01")
    assert len(packets) == 2
    assert prov["format"] == "csv"
    assert len(prov["sha256"]) == 64
    assert prov["raw_rows"] == 3
    assert prov["loaded_packets"] == 2
    assert prov["skipped_invalid_rows"] == 1
    assert prov["is_official_organiser_dataset"] is True

    # Ensure causal filter still blocks P2 at step 2
    res = reconstruct_blackout_state(packets, current_step=2, dataset_label=prov["dataset_label"])
    assert res["temporal_filter"]["future_packets_blocked"] == 1


def test_load_json_packet_file_and_reject_blind_label_columns(tmp_path: Path):
    ok_json = tmp_path / "BLIND01.json"
    ok_json.write_text(
        json.dumps({
            "packets": [
                {
                    "packet_id": "J1",
                    "sensor_id": "S2",
                    "row": 10,
                    "col": 12,
                    "event_step": 0,
                    "available_step": 1,
                    "reported_state": "unburned",
                    "confidence": 0.92,
                }
            ]
        }),
        encoding="utf-8",
    )
    packets, prov = load_and_validate_packet_file(ok_json, dataset_label="BLIND01")
    assert len(packets) == 1
    assert prov["format"] == "json"

    leaked_csv = tmp_path / "BLIND02_leaked.csv"
    leaked_csv.write_text(
        "packet_id,sensor_id,row,col,event_step,available_step,reported_state,confidence,ground_truth\n"
        "P1,S1,10,10,0,0,burning,0.9,burning\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="blind/ground-truth label"):
        load_and_validate_packet_file(leaked_csv, dataset_label="BLIND02")


def test_load_packet_file_rejects_missing_required_columns(tmp_path: Path):
    bad = tmp_path / "missing_cols.csv"
    bad.write_text("packet_id,sensor_id,row,col\nP1,S1,1,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Missing required BLACKOUT packet columns"):
        load_and_validate_packet_file(bad)
