"""Reproducible Scientific Benchmark Suite for FIRELINE + THE BLACKOUT.

Evaluates (strictly labelled synthetic benchmarks — never official CAL01/BLIND01/BLIND02):
1. BLACKOUT causal reconstruction & 30m/60m probabilistic forecasts using proper
   scoring rules (Brier score, Log Loss, Precision, Recall) against authoritative
   FireEngine ground truth across a simulated delayed/noisy/dropout sensor stream.
2. Temporal leakage invariance assertion (appending future packets MUST produce
   identical reconstruction & forecast outputs).
3. 10-seed Baseline vs. Optimised resource allocation evaluation (mean, median, std,
   win rate, travel distance, resource usage).
4. Automated requirement-to-code traceability verification.

Outputs machine-readable JSON to `data/models/scientific_benchmark_report.json`.
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config.settings import SIMULATION_INTERVAL_MINUTES
from backend.data.preprocessing import build_demo_environment
from backend.services.blackout import (
    GRID_SIZE,
    SensorPacket,
    reconstruct_blackout_state,
    score_blackout_predictions,
)
from backend.services.evaluation import run_baseline_vs_optimised
from backend.simulation.environment import EnvironmentManager
from backend.simulation.fire_engine import FireEngine, FireState
from backend.simulation.grid_manager import GridManager

OUT_PATH = ROOT / "data" / "models" / "scientific_benchmark_report.json"
TRACE_PATH = ROOT / "data" / "models" / "requirement_traceability.json"


def _build_ground_truth_and_sensor_stream(seed: int = 42, max_step: int = 10):
    grid = GridManager()
    env = EnvironmentManager()
    build_demo_environment(
        grid,
        env,
        scenario_name="synthetic_blackout_eval",
        wind_speed=8.0,
        wind_direction_degrees=85.0,
        moisture_base=0.25,
        vegetation_base=0.78,
    )
    engine = FireEngine(
        grid,
        env,
        enable_propagation=True,
        seed=seed,
        interval_minutes=SIMULATION_INTERVAL_MINUTES,
    )
    engine.ignite_cell(30, 24)

    truth_burning: dict[int, set[tuple[int, int]]] = {}
    truth_affected: dict[int, set[tuple[int, int]]] = {}
    packets: list[SensorPacket] = []
    pkt_idx = 0

    for step in range(max_step + 1):
        burning = {(r, c) for r, c in engine.get_active_burning_cells()}
        burned = {
            (r, c)
            for r in range(GRID_SIZE)
            for c in range(GRID_SIZE)
            if grid.get_cell(r, c).state == FireState.BURNED.value
        }
        truth_burning[step] = burning
        truth_affected[step] = burning | burned

        # Emit partial observations (sample ~65% of active burning cells with realistic delay/noise)
        for idx, (r, c) in enumerate(sorted(burning)):
            if idx % 3 == 2:
                continue  # Missing observation (partial observability)
            delay = 0 if idx % 2 == 0 else 2
            pkt_idx += 1
            packets.append(
                SensorPacket(
                    packet_id=f"SYN-{pkt_idx:04d}",
                    sensor_id=f"SNS-{(r + c) % 6}",
                    row=r,
                    col=c,
                    event_step=step,
                    available_step=step + delay,
                    reported_state="burning",
                    confidence=0.88 if delay == 0 else 0.74,
                    temperature_c=410.0,
                    humidity_pct=20.0,
                )
            )
            # Inject 1 conflicting packet from degraded sensor SNS-NOISY
            if step == 3 and idx == 0:
                pkt_idx += 1
                packets.append(
                    SensorPacket(
                        packet_id=f"SYN-{pkt_idx:04d}",
                        sensor_id="SNS-NOISY",
                        row=r,
                        col=c,
                        event_step=step,
                        available_step=step,
                        reported_state="unburned",
                        confidence=0.52,
                        temperature_c=38.0,
                        humidity_pct=40.0,
                    )
                )

        if step < max_step:
            engine.advance_step()

    return truth_burning, truth_affected, packets


def _build_forecast_prob_grid(result: dict, horizon_key: str) -> list[list[float]]:
    grid = [[0.0] * GRID_SIZE for _ in range(GRID_SIZE)]
    h = result["forecasts"][horizon_key]
    prob_field = (
        "prob_newly_affected_30m"
        if horizon_key == "horizon_30m"
        else "prob_newly_affected_60m"
    )
    for item in h.get("top_cells", []):
        r, c = int(item["row"]), int(item["col"])
        grid[r][c] = float(item.get(prob_field, 0.0))
    return grid


def run_blackout_benchmark(checkpoint: int = 4, seed: int = 42) -> dict:
    truth_burning, truth_affected, packets = _build_ground_truth_and_sensor_stream(
        seed=seed, max_step=checkpoint + 6
    )

    res = reconstruct_blackout_state(
        packets=packets,
        current_step=checkpoint,
        wind_speed_mps=8.0,
        wind_direction_deg=85.0,
        dataset_label="SYNTHETIC_BENCHMARK_NOT_OFFICIAL",
    )

    # Leakage invariance check: append adversarial future packets (available_step > checkpoint)
    future_pkts = [
        SensorPacket("FUT-1", "SNS-0", 5, 5, event_step=checkpoint, available_step=checkpoint + 3, reported_state="burning", confidence=0.99),
        SensorPacket("FUT-2", "SNS-1", 55, 55, event_step=checkpoint, available_step=checkpoint + 5, reported_state="burning", confidence=0.99),
    ]
    res_fut = reconstruct_blackout_state(
        packets=packets + future_pkts,
        current_step=checkpoint,
        wind_speed_mps=8.0,
        wind_direction_deg=85.0,
        dataset_label="SYNTHETIC_BENCHMARK_NOT_OFFICIAL",
    )
    leakage_free = (
        res["reconstruction_summary"] == res_fut["reconstruction_summary"]
        and res["forecasts"] == res_fut["forecasts"]
        and res_fut["temporal_filter"]["future_packets_blocked"] == res["temporal_filter"]["future_packets_blocked"] + 2
    )

    # Newly affected ground truth sets
    new_30m_gt = truth_affected[checkpoint + 3] - truth_affected[checkpoint]
    new_60m_gt = truth_affected[checkpoint + 6] - truth_affected[checkpoint]

    # Full 64x64 probabilistic grid scoring (all 4,096 cells — not truncated top-12)
    grids = res["probability_grids"]
    grid_30m = grids["newly_affected_30m"]
    grid_60m = grids["newly_affected_60m"]
    grid_burn = grids["active_burning"]

    score_active = score_blackout_predictions(grid_burn, truth_burning[checkpoint], threshold=0.5)
    score_30m = score_blackout_predictions(grid_30m, new_30m_gt, threshold=0.25)
    score_60m = score_blackout_predictions(grid_60m, new_60m_gt, threshold=0.25)

    return {
        "benchmark_label": "SYNTHETIC_BENCHMARK_NOT_OFFICIAL",
        "seed": seed,
        "checkpoint_step": checkpoint,
        "full_grid_scored": True,
        "temporal_filter": res["temporal_filter"],
        "reconstruction_summary": res["reconstruction_summary"],
        "temporal_leakage_invariance_passed": leakage_free and (res["probability_grids"] == res_fut["probability_grids"]),
        "horizons_distinct": (
            res["forecasts"]["horizon_30m"]["newly_affected_cells_ge_15pct"]
            != res["forecasts"]["horizon_60m"]["newly_affected_cells_ge_15pct"]
            and grid_30m != grid_60m
        ),
        "active_burning_scores": score_active,
        "horizon_30m_scores": score_30m,
        "horizon_60m_scores": score_60m,
        "ground_truth_counts": {
            f"burning_t{checkpoint}": len(truth_burning[checkpoint]),
            f"newly_affected_30m_t{checkpoint+3}": len(new_30m_gt),
            f"newly_affected_60m_t{checkpoint+6}": len(new_60m_gt),
        },
        "note": (
            "Evaluated on deterministic synthetic FireEngine ground truth ONLY. "
            "NOT official CAL01, BLIND01, or BLIND02 organiser results."
        ),
    }


def run_multiseed_optimisation(seeds: tuple[int, ...] = (42, 7, 13, 21, 99, 3, 17, 29, 55, 88)) -> dict:
    per_seed = []
    b_areas, o_areas, b_travel, o_travel, b_res, o_res = [], [], [], [], [], []
    wins = 0
    for s in seeds:
        ev = run_baseline_vs_optimised(seed=s, steps=24)
        b = ev["baseline"]
        o = ev["optimised"]
        win = o["burned_area_ha"] < b["burned_area_ha"]
        wins += int(win)
        b_areas.append(b["burned_area_ha"])
        o_areas.append(o["burned_area_ha"])
        b_travel.append(b["total_travel_distance_cells"])
        o_travel.append(o["total_travel_distance_cells"])
        b_res.append(b["resource_usage"])
        o_res.append(o["resource_usage"])
        per_seed.append({
            "seed": s,
            "baseline_burned_ha": b["burned_area_ha"],
            "optimised_burned_ha": o["burned_area_ha"],
            "delta_ha": round(o["burned_area_ha"] - b["burned_area_ha"], 2),
            "optimised_won": win,
            "baseline_travel": b["total_travel_distance_cells"],
            "optimised_travel": o["total_travel_distance_cells"],
        })

    mean_b = statistics.mean(b_areas)
    mean_o = statistics.mean(o_areas)
    return {
        "n_seeds": len(seeds),
        "steps_per_run": 24,
        "wins": wins,
        "win_rate": round(wins / len(seeds), 3),
        "baseline_mean_burned_ha": round(mean_b, 2),
        "optimised_mean_burned_ha": round(mean_o, 2),
        "mean_reduction_ha": round(mean_b - mean_o, 2),
        "mean_reduction_pct": round(((mean_b - mean_o) / mean_b) * 100.0, 2) if mean_b > 0 else None,
        "baseline_median_burned_ha": round(statistics.median(b_areas), 2),
        "optimised_median_burned_ha": round(statistics.median(o_areas), 2),
        "baseline_std_burned_ha": round(statistics.pstdev(b_areas), 2),
        "optimised_std_burned_ha": round(statistics.pstdev(o_areas), 2),
        "baseline_mean_travel": round(statistics.mean(b_travel), 2),
        "optimised_mean_travel": round(statistics.mean(o_travel), 2),
        "baseline_mean_resource": round(statistics.mean(b_res), 2),
        "optimised_mean_resource": round(statistics.mean(o_res), 2),
        "per_seed": per_seed,
    }


def build_traceability_matrix() -> dict:
    requirements = [
        ("REQ-01", "Authoritative 64x64 100m 10-min FireEngine", "backend/simulation/fire_engine.py", "backend/tests/test_fire_engine.py"),
        ("REQ-02", "Resource allocator & multi-seed evaluation", "backend/agents/resource_allocator.py", "backend/tests/test_resource_allocator.py"),
        ("REQ-03", "BLACKOUT causal filter & reconstruction", "backend/services/blackout.py", "backend/tests/test_blackout.py"),
        ("REQ-04", "BLACKOUT organiser CSV/JSON loader + SHA-256", "backend/services/blackout.py", "backend/tests/test_blackout_loader.py"),
        ("REQ-05", "Dataset engineering & synthetic generator", "scripts/dataset_engineering_and_synth.py", "backend/tests/test_model_eval_endpoint.py"),
        ("REQ-06", "v2.0.0 5-model training & warm_start", "scripts/train_and_evaluate_fireline_ai.py", "backend/tests/test_model_eval_endpoint.py"),
        ("REQ-07", "Adaption AI honest offline status & artifact check", "backend/services/adaption_client.py", "backend/tests/test_adaption_client.py"),
        ("REQ-08", "Adaption AI <=5-credit hard-capped runner", "scripts/run_adaption_adaptive_data.py", "backend/tests/test_adaption_runner.py"),
        ("REQ-09", "Frontend 7-tab command workstation & contrast", "frontend/src/App.jsx", "frontend/src/__tests__/App.navigation.test.jsx"),
        ("REQ-10", "Scenario risk prediction, 1h/3h/6h forecast & CSV", "frontend/src/components/ScenarioRiskPanel.jsx", "frontend/src/__tests__/ScenarioRiskAndCsv.test.jsx"),
        ("REQ-11", "Adaption AI independent status dashboard", "frontend/src/components/adaption/AdaptionStatusView.jsx", "frontend/src/__tests__/BlackoutAdaptionViews.test.jsx"),
        ("REQ-12", "Offline launcher & port/health checks", "scripts/start_fireline_offline.ps1", "docs-and-assets/HACKATHON_DEMO_RUNBOOK.md"),
    ]
    rows = []
    all_exist = True
    for rid, desc, impl, test in requirements:
        impl_ok = (ROOT / impl).is_file()
        test_ok = (ROOT / test).is_file()
        if not (impl_ok and test_ok):
            all_exist = False
        rows.append({
            "id": rid,
            "requirement": desc,
            "implementation": impl,
            "implementation_exists": impl_ok,
            "verification": test,
            "verification_exists": test_ok,
        })
    return {"all_linked_files_exist": all_exist, "total_requirements": len(rows), "matrix": rows}


def main() -> int:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    blackout = run_blackout_benchmark(checkpoint=4, seed=42)
    opt = run_multiseed_optimisation()
    trace = build_traceability_matrix()

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "blackout_synthetic_benchmark": blackout,
        "multiseed_optimisation_10_seeds": opt,
        "requirement_traceability_verified": trace["all_linked_files_exist"],
    }
    OUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    TRACE_PATH.write_text(json.dumps(trace, indent=2), encoding="utf-8")

    print(json.dumps({
        "blackout_leakage_free": blackout["temporal_leakage_invariance_passed"],
        "blackout_horizons_distinct": blackout["horizons_distinct"],
        "horizon_30m_brier": blackout["horizon_30m_scores"]["brier_score"],
        "horizon_30m_logloss": blackout["horizon_30m_scores"]["log_loss"],
        "horizon_60m_brier": blackout["horizon_60m_scores"]["brier_score"],
        "horizon_60m_logloss": blackout["horizon_60m_scores"]["log_loss"],
        "opt_10_seeds_wins": f"{opt['wins']}/{opt['n_seeds']}",
        "opt_baseline_mean_ha": opt["baseline_mean_burned_ha"],
        "opt_optimised_mean_ha": opt["optimised_mean_burned_ha"],
        "opt_mean_reduction_pct": opt["mean_reduction_pct"],
        "traceability_all_exist": trace["all_linked_files_exist"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
