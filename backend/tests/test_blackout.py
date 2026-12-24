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


def test_zero_future_leakage_invariance():
    base_packets = [
        SensorPacket("P1", "S1", 20, 20, event_step=0, available_step=1, reported_state="burning", confidence=0.9),
        SensorPacket("P2", "S1", 20, 21, event_step=1, available_step=2, reported_state="burning", confidence=0.85),
    ]
    with_future = base_packets + [
        SensorPacket("PF1", "S2", 25, 25, event_step=0, available_step=5, reported_state="burning", confidence=0.99),
        SensorPacket("PF2", "S2", 30, 30, event_step=2, available_step=6, reported_state="burning", confidence=0.99),
    ]
    r_base = reconstruct_blackout_state(base_packets, current_step=2)
    r_fut = reconstruct_blackout_state(with_future, current_step=2)
    assert r_fut["reconstruction_summary"] == r_base["reconstruction_summary"]
    assert r_fut["forecasts"] == r_base["forecasts"]
    assert r_fut["temporal_filter"]["future_packets_blocked"] == 2


def test_sensor_reliability_degrades_on_conflict_and_dropout():
    pkts = [
        SensorPacket("P1", "S1", 10, 10, event_step=0, available_step=0, reported_state="burning", confidence=0.9),
        SensorPacket("P2", "S2", 10, 10, event_step=0, available_step=0, reported_state="unburned", confidence=0.8),
    ]
    early = reconstruct_blackout_state(pkts, current_step=0)
    later = reconstruct_blackout_state(pkts, current_step=5)
    e_s1 = next(s for s in early["sensor_health"] if s["sensor_id"] == "S1")
    l_s1 = next(s for s in later["sensor_health"] if s["sensor_id"] == "S1")
    assert e_s1["status"] == "degraded"
    assert l_s1["status"] == "dropout"
    assert l_s1["reliability_score"] < e_s1["reliability_score"]


def test_blackout_reconstruct_endpoint_validation():
    from fastapi.testclient import TestClient
    from backend.main import app

    client = TestClient(app)
    bad_step = client.post("/api/blackout/reconstruct", json={"current_step": -1, "packets": []})
    assert bad_step.status_code == 400
    bad_pkt = client.post("/api/blackout/reconstruct", json={"current_step": 1, "packets": [{"packet_id": "X"}]})
    assert bad_pkt.status_code == 400


def test_score_blackout_predictions_computes_brier_logloss_precision_recall():
    from backend.services.blackout import GRID_SIZE, score_blackout_predictions

    probs = [[0.0] * GRID_SIZE for _ in range(GRID_SIZE)]
    probs[10][10] = 0.9
    probs[10][11] = 0.8
    probs[10][12] = 0.1
    truth = {(10, 10), (10, 12)}
    metrics = score_blackout_predictions(probs, truth, threshold=0.5)
    assert metrics["n_cells"] == GRID_SIZE * GRID_SIZE
    assert metrics["tp"] == 1
    assert metrics["fp"] == 1
    assert metrics["fn"] == 1
    assert metrics["precision"] == 0.5
    assert metrics["recall"] == 0.5
    assert 0.0 < metrics["brier_score"] < 0.001
    assert 0.0 < metrics["log_loss"] < 0.01


def test_full_64x64_probability_grids_shape_bounds_distinct_and_leakage_free():
    import math
    from backend.services.blackout import GRID_SIZE

    base = build_synthetic_calibration_stream()
    r1 = reconstruct_blackout_state(base, current_step=4)
    r2 = reconstruct_blackout_state(
        base + [SensorPacket("ADV-FUT", "SNS-A1", 5, 5, event_step=4, available_step=9, reported_state="burning", confidence=0.99)],
        current_step=4,
    )
    grids = r1["probability_grids"]
    assert grids["rows"] == GRID_SIZE == 64
    assert grids["cols"] == GRID_SIZE == 64
    keys = ("active_burning", "cumulative_affected", "newly_affected_30m", "newly_affected_60m", "uncertainty")
    for k in keys:
        g = grids[k]
        assert len(g) == GRID_SIZE
        assert all(len(row) == GRID_SIZE for row in g)
        assert all(math.isfinite(v) and 0.0 <= v <= 1.0 for row in g for v in row)
    # 30m and 60m probability grids must be genuinely distinct
    assert grids["newly_affected_30m"] != grids["newly_affected_60m"]
    # Zero future leakage across ALL 5 full 64x64 grids
    assert grids == r2["probability_grids"]
