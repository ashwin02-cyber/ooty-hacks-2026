import pytest
from backend.services.blackout import (
    SensorPacket,
    build_synthetic_calibration_stream,
    filter_available_packets,
    reconstruct_blackout_state,
)


def test_strict_temporal_availability_blocks_future_packets():
    packets = [
        SensorPacket("P1", "S1", 10, 10, event_step=0, available_step=0, reported_state="burning", confidence=0.9),
        SensorPacket("P2", "S1", 15, 15, event_step=1, available_step=5, reported_state="burning", confidence=0.95),
    ]
    accepted, stats = filter_available_packets(packets, current_step=2)
    assert [p.packet_id for p in accepted] == ["P1"]
    assert stats["future_packets_blocked"] == 1


def test_filters_duplicates_invalid_coords_and_implausible_measurements():
    packets = [
        SensorPacket("P1", "S1", 10, 10, event_step=0, available_step=0, reported_state="burning", confidence=0.9, temperature_c=350.0),
        SensorPacket("P1", "S1", 10, 10, event_step=0, available_step=1, reported_state="burning", confidence=0.9, temperature_c=350.0),
        SensorPacket("P2", "S1", 64, 10, event_step=0, available_step=1, reported_state="burning", confidence=0.9),
        SensorPacket("P3", "S2", 12, 12, event_step=0, available_step=1, reported_state="burning", confidence=0.9, temperature_c=9999.0),
        SensorPacket("P4", "S2", 12, 13, event_step=0, available_step=1, reported_state="burning", confidence=1.5),
    ]
    accepted, stats = filter_available_packets(packets, current_step=2)
    assert len(accepted) == 1
    assert stats["duplicate_packets_ignored"] == 1
    assert stats["invalid_coordinate_packets"] == 1
    assert stats["implausible_packets_rejected"] == 2


def test_reconstruction_handles_conflicts_dropout_and_distinct_30m_60m_forecasts():
    packets = build_synthetic_calibration_stream()
    result = reconstruct_blackout_state(
        packets=packets,
        current_step=4,
        units=[
            {"unit_id": "FF-01", "row": 27, "col": 27, "status": "available", "cooldown_remaining": 0},
        ],
    )
    assert result["is_synthetic_benchmark"] is True
    assert result["temporal_filter"]["future_packets_blocked"] == 1
    assert result["temporal_filter"]["duplicate_packets_ignored"] == 1
    assert result["temporal_filter"]["implausible_packets_rejected"] == 1
    assert result["reconstruction_summary"]["conflicting_cells"] >= 1
    assert result["reconstruction_summary"]["unobserved_cells"] > 4000
    assert result["reconstruction_summary"]["mean_uncertainty"] > 0.7

    h30 = result["forecasts"]["horizon_30m"]
    h60 = result["forecasts"]["horizon_60m"]
    assert h30["minutes_ahead"] == 30
    assert h60["minutes_ahead"] == 60
    assert h60["newly_affected_cells_ge_15pct"] > h30["newly_affected_cells_ge_15pct"]

    statuses = {s["sensor_id"]: s["status"] for s in result["sensor_health"]}
    assert statuses["SNS-E5"] == "dropout"
    assert statuses["SNS-D4"] == "degraded"
    assert len(result["containment_recommendations"]) >= 1
    assert result["containment_recommendations"][0]["recommended_unit_id"] == "FF-01"


def test_unknown_cells_are_never_marked_confirmed_burning():
    result = reconstruct_blackout_state(packets=[], current_step=2)
    assert result["reconstruction_summary"]["confirmed_burning_cells"] == 0
    assert result["reconstruction_summary"]["estimated_burning_cells"] == 0
    assert result["reconstruction_summary"]["unobserved_cells"] == 4096
