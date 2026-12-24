"""THE BLACKOUT — Partial-observability wildfire reconstruction, forecasting & containment.

Strictly enforces temporal availability filtering (`available_step <= current_step`)
so future-arriving sensor packets never leak into earlier checkpoints.

NOTE: Supplied organiser datasets (CAL01, BLIND01, BLIND02) are loaded via
`evaluate_packet_stream()` once provided. When absent, `build_synthetic_calibration_stream()`
generates a clearly labelled SYNTHETIC_DEMO_BLACKOUT packet stream solely for offline
verification and demonstration — never presented as BLIND01/BLIND02 results.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

GRID_SIZE = 64
CELL_SIZE_METERS = 100.0
CELL_AREA_HECTARES = (CELL_SIZE_METERS * CELL_SIZE_METERS) / 10000.0
STEP_MINUTES = 10

VALID_REPORTED_STATES = {"unburned", "burning", "burned", "non_fuel"}


@dataclass(frozen=True)
class SensorPacket:
    packet_id: str
    sensor_id: str
    row: int
    col: int
    event_step: int
    available_step: int
    reported_state: str
    confidence: float
    temperature_c: float | None = None
    humidity_pct: float | None = None


@dataclass
class SensorHealth:
    sensor_id: str
    total_packets_received: int = 0
    duplicate_packets_ignored: int = 0
    delayed_packets: int = 0
    implausible_packets: int = 0
    conflict_events: int = 0
    last_event_step: int | None = None
    reliability_score: float = 1.0
    status: str = "healthy"  # healthy | degraded | dropout


def is_valid_cell(row: int, col: int) -> bool:
    return (
        isinstance(row, int)
        and not isinstance(row, bool)
        and isinstance(col, int)
        and not isinstance(col, bool)
        and 0 <= row < GRID_SIZE
        and 0 <= col < GRID_SIZE
    )


def is_implausible_measurement(packet: SensorPacket) -> bool:
    if packet.reported_state not in VALID_REPORTED_STATES:
        return True
    if not (0.0 <= packet.confidence <= 1.0) or not math.isfinite(packet.confidence):
        return True
    if packet.temperature_c is not None:
        if not math.isfinite(packet.temperature_c) or packet.temperature_c < -30.0 or packet.temperature_c > 1200.0:
            return True
    if packet.humidity_pct is not None:
        if not math.isfinite(packet.humidity_pct) or packet.humidity_pct < 0.0 or packet.humidity_pct > 100.0:
            return True
    return False


def filter_available_packets(
    packets: list[SensorPacket],
    current_step: int,
) -> tuple[list[SensorPacket], dict[str, Any]]:
    """Strict causal filter: keep only packets with `available_step <= current_step`."""
    accepted: list[SensorPacket] = []
    seen_ids: set[str] = set()
    future_blocked = 0
    duplicates = 0
    invalid_coords = 0
    implausible = 0

    for pkt in packets:
        if pkt.available_step > current_step:
            future_blocked += 1
            continue
        if pkt.packet_id in seen_ids:
            duplicates += 1
            continue
        seen_ids.add(pkt.packet_id)
        if not is_valid_cell(pkt.row, pkt.col):
            invalid_coords += 1
            continue
        if is_implausible_measurement(pkt):
            implausible += 1
            continue
        accepted.append(pkt)

    stats = {
        "current_step": current_step,
        "total_input_packets": len(packets),
        "accepted_packets": len(accepted),
        "future_packets_blocked": future_blocked,
        "duplicate_packets_ignored": duplicates,
        "invalid_coordinate_packets": invalid_coords,
        "implausible_packets_rejected": implausible,
    }
    return accepted, stats


def _compute_sensor_health(
    all_available: list[SensorPacket],
    raw_packets_seen: list[SensorPacket],
    current_step: int,
    conflict_sensors: dict[str, int],
) -> list[SensorHealth]:
    health_map: dict[str, SensorHealth] = {}
    seen_ids: set[str] = set()

    for pkt in raw_packets_seen:
        if pkt.available_step > current_step:
            continue
        h = health_map.setdefault(pkt.sensor_id, SensorHealth(sensor_id=pkt.sensor_id))
        if pkt.packet_id in seen_ids:
            h.duplicate_packets_ignored += 1
            continue
        seen_ids.add(pkt.packet_id)
        h.total_packets_received += 1
        if pkt.available_step > pkt.event_step:
            h.delayed_packets += 1
        if not is_valid_cell(pkt.row, pkt.col) or is_implausible_measurement(pkt):
            h.implausible_packets += 1
        if h.last_event_step is None or pkt.event_step > h.last_event_step:
            h.last_event_step = pkt.event_step

    for sid, h in health_map.items():
        h.conflict_events = conflict_sensors.get(sid, 0)
        denom = max(1, h.total_packets_received)
        penalty = (
            0.35 * (h.implausible_packets / denom)
            + 0.25 * (h.conflict_events / denom)
            + 0.15 * (h.delayed_packets / denom)
            + 0.10 * (h.duplicate_packets_ignored / denom)
        )
        # Dropout check: silent for 4+ steps
        silent_steps = (current_step - h.last_event_step) if h.last_event_step is not None else current_step
        if silent_steps >= 4:
            penalty += 0.30
        h.reliability_score = round(max(0.05, min(1.0, 1.0 - penalty)), 3)
        if silent_steps >= 4 or h.reliability_score < 0.45:
            h.status = "dropout"
        elif h.reliability_score < 0.78 or h.conflict_events > 0 or h.implausible_packets > 0:
            h.status = "degraded"
        else:
            h.status = "healthy"

    return sorted(health_map.values(), key=lambda x: x.sensor_id)


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, round(v, 4)))


def reconstruct_blackout_state(
    packets: list[SensorPacket],
    current_step: int,
    units: list[dict[str, Any]] | None = None,
    wind_speed_mps: float = 5.0,
    wind_direction_deg: float = 90.0,
    dataset_label: str = "SYNTHETIC_DEMO_BLACKOUT",
    spread_rate_scale: float = 1.0,
) -> dict[str, Any]:
    """Reconstruct hidden wildfire state, reliability, 30m/60m forecasts, and containment plan."""
    accepted, filter_stats = filter_available_packets(packets, current_step)

    # Group accepted observations by cell
    cell_obs: dict[tuple[int, int], list[SensorPacket]] = {}
    for pkt in accepted:
        cell_obs.setdefault((pkt.row, pkt.col), []).append(pkt)

    # Track per-cell state weights and conflicts
    confirmed_burning: list[tuple[int, int]] = []
    confirmed_burned: list[tuple[int, int]] = []
    estimated_burning: list[tuple[int, int]] = []
    conflicting_cells: list[tuple[int, int]] = []
    conflict_sensors: dict[str, int] = {}

    burning_prob = [[0.0] * GRID_SIZE for _ in range(GRID_SIZE)]
    affected_prob = [[0.0] * GRID_SIZE for _ in range(GRID_SIZE)]
    uncertainty = [[0.85] * GRID_SIZE for _ in range(GRID_SIZE)]  # High default where unobserved
    cell_status: dict[tuple[int, int], str] = {}

    for (r, c), obs in cell_obs.items():
        # Recency & confidence weighting
        state_weights: dict[str, float] = {}
        latest_step = max(o.event_step for o in obs)
        seen_states: set[str] = set()
        for o in obs:
            age = max(0, current_step - o.event_step)
            recency = math.exp(-0.18 * age)
            w = max(0.05, o.confidence) * recency
            state_weights[o.reported_state] = state_weights.get(o.reported_state, 0.0) + w
            if o.event_step == latest_step:
                seen_states.add(o.reported_state)

        total_w = sum(state_weights.values()) or 1.0
        p_burn = state_weights.get("burning", 0.0) / total_w
        p_burned = state_weights.get("burned", 0.0) / total_w
        # Cumulative affected state is monotonically informed by any historical burning/burned evidence
        hist_affected = [
            o.confidence for o in obs if o.reported_state in {"burning", "burned"}
        ]
        p_hist = max(hist_affected) * 0.9 if hist_affected else 0.0
        p_aff = min(1.0, max(p_burn + p_burned, p_hist))

        has_conflict = len(seen_states) > 1
        if has_conflict:
            conflicting_cells.append((r, c))
            for o in obs:
                if o.event_step == latest_step:
                    conflict_sensors[o.sensor_id] = conflict_sensors.get(o.sensor_id, 0) + 1

        burning_prob[r][c] = _clamp01(p_burn)
        affected_prob[r][c] = _clamp01(p_aff)
        max_conf = max(o.confidence for o in obs)
        recency_best = math.exp(-0.12 * max(0, current_step - latest_step))
        unc = 1.0 - (max_conf * recency_best * (0.65 if has_conflict else 1.0))
        uncertainty[r][c] = _clamp01(unc)

        if has_conflict:
            cell_status[(r, c)] = "conflicting"
            if p_burn >= 0.45:
                estimated_burning.append((r, c))
        elif p_burn >= 0.72 and max_conf >= 0.7 and (current_step - latest_step) <= 2:
            cell_status[(r, c)] = "confirmed_burning"
            confirmed_burning.append((r, c))
        elif p_burned >= 0.72 and max_conf >= 0.7:
            cell_status[(r, c)] = "confirmed_burned"
            confirmed_burned.append((r, c))
        elif p_burn >= 0.35:
            cell_status[(r, c)] = "estimated_burning"
            estimated_burning.append((r, c))
        else:
            cell_status[(r, c)] = "confirmed_unburned"

    # Spatial neighbourhood inference for unobserved cells adjacent to burning/estimated cells
    seed_cells = set(confirmed_burning) | set(estimated_burning)
    for r, c in seed_cells:
        src_p = burning_prob[r][c]
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if not is_valid_cell(nr, nc) or (nr, nc) in cell_status:
                    continue
                inferred = src_p * 0.28
                if inferred > burning_prob[nr][nc]:
                    burning_prob[nr][nc] = _clamp01(inferred)
                    affected_prob[nr][nc] = _clamp01(max(affected_prob[nr][nc], inferred))
                    uncertainty[nr][nc] = _clamp01(0.75)

    # Distinct 30-minute (3-step) and 60-minute (6-step) newly-affected probability forecasts
    rad = math.radians(wind_direction_deg)
    wind_dr, wind_dc = math.cos(rad), math.sin(rad)
    base_spread = min(0.85, (0.22 + 0.04 * max(0.0, wind_speed_mps)) * max(0.05, float(spread_rate_scale)))

    def propagate(src_prob: list[list[float]], steps: int) -> list[list[float]]:
        cur = [row[:] for row in src_prob]
        for _ in range(steps):
            nxt = [row[:] for row in cur]
            for r in range(GRID_SIZE):
                for c in range(GRID_SIZE):
                    if cur[r][c] < 0.08:
                        continue
                    for dr in (-1, 0, 1):
                        for dc in (-1, 0, 1):
                            if dr == 0 and dc == 0:
                                continue
                            nr, nc = r + dr, c + dc
                            if not is_valid_cell(nr, nc):
                                continue
                            norm = math.hypot(dr, dc)
                            align = ((dr / norm) * wind_dr + (dc / norm) * wind_dc)
                            dir_factor = 1.0 + 0.35 * align
                            p_ign = min(0.92, cur[r][c] * base_spread * dir_factor / norm)
                            # Noisy-OR combination
                            nxt[nr][nc] = _clamp01(1.0 - (1.0 - nxt[nr][nc]) * (1.0 - p_ign))
            cur = nxt
        return cur

    after_30m = propagate(burning_prob, 3)
    after_60m = propagate(burning_prob, 6)

    new_30m_grid = [[0.0] * GRID_SIZE for _ in range(GRID_SIZE)]
    new_60m_grid = [[0.0] * GRID_SIZE for _ in range(GRID_SIZE)]
    new_30m_cells = 0
    new_60m_cells = 0
    top_forecast_30m: list[dict[str, Any]] = []
    top_forecast_60m: list[dict[str, Any]] = []

    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            p30 = _clamp01(max(0.0, after_30m[r][c] - affected_prob[r][c]))
            p60 = _clamp01(max(0.0, after_60m[r][c] - affected_prob[r][c]))
            new_30m_grid[r][c] = p30
            new_60m_grid[r][c] = p60
            if p30 >= 0.15:
                new_30m_cells += 1
                top_forecast_30m.append({"row": r, "col": c, "prob_newly_affected_30m": p30})
            if p60 >= 0.15:
                new_60m_cells += 1
                top_forecast_60m.append({"row": r, "col": c, "prob_newly_affected_60m": p60})

    top_forecast_30m.sort(key=lambda x: x["prob_newly_affected_30m"], reverse=True)
    top_forecast_60m.sort(key=lambda x: x["prob_newly_affected_60m"], reverse=True)

    # Uncertainty-aware containment recommendations
    recommendations = _build_containment_recommendations(
        burning_prob=burning_prob,
        uncertainty=uncertainty,
        after_30m=after_30m,
        affected_prob=affected_prob,
        units=units or [],
    )

    sensor_health = _compute_sensor_health(accepted, packets, current_step, conflict_sensors)
    observed_count = len(cell_obs)
    unobserved_count = GRID_SIZE * GRID_SIZE - observed_count

    return {
        "dataset_label": dataset_label,
        "is_synthetic_benchmark": dataset_label == "SYNTHETIC_DEMO_BLACKOUT",
        "current_step": current_step,
        "elapsed_minutes": current_step * STEP_MINUTES,
        "grid_size": GRID_SIZE,
        "cell_size_meters": CELL_SIZE_METERS,
        "temporal_filter": filter_stats,
        "reconstruction_summary": {
            "observed_cells": observed_count,
            "unobserved_cells": unobserved_count,
            "confirmed_burning_cells": len(confirmed_burning),
            "confirmed_burned_cells": len(confirmed_burned),
            "estimated_burning_cells": len(estimated_burning),
            "conflicting_cells": len(conflicting_cells),
            "mean_uncertainty": _clamp01(
                sum(uncertainty[r][c] for r in range(GRID_SIZE) for c in range(GRID_SIZE))
                / (GRID_SIZE * GRID_SIZE)
            ),
            "confirmed_burning_area_ha": round(len(confirmed_burning) * CELL_AREA_HECTARES, 2),
            "estimated_burning_area_ha": round(len(estimated_burning) * CELL_AREA_HECTARES, 2),
        },
        "forecasts": {
            "horizon_30m": {
                "steps_ahead": 3,
                "minutes_ahead": 30,
                "newly_affected_cells_ge_15pct": new_30m_cells,
                "newly_affected_area_ha_est": round(new_30m_cells * CELL_AREA_HECTARES, 2),
                "top_cells": top_forecast_30m[:12],
            },
            "horizon_60m": {
                "steps_ahead": 6,
                "minutes_ahead": 60,
                "newly_affected_cells_ge_15pct": new_60m_cells,
                "newly_affected_area_ha_est": round(new_60m_cells * CELL_AREA_HECTARES, 2),
                "top_cells": top_forecast_60m[:12],
            },
        },
        "probability_grids": {
            "rows": GRID_SIZE,
            "cols": GRID_SIZE,
            "active_burning": burning_prob,
            "cumulative_affected": affected_prob,
            "newly_affected_30m": new_30m_grid,
            "newly_affected_60m": new_60m_grid,
            "uncertainty": uncertainty,
        },
        "sensor_health": [
            {
                "sensor_id": h.sensor_id,
                "total_packets_received": h.total_packets_received,
                "duplicate_packets_ignored": h.duplicate_packets_ignored,
                "delayed_packets": h.delayed_packets,
                "implausible_packets": h.implausible_packets,
                "conflict_events": h.conflict_events,
                "last_event_step": h.last_event_step,
                "reliability_score": h.reliability_score,
                "status": h.status,
            }
            for h in sensor_health
        ],
        "containment_recommendations": recommendations,
        "limitations": [
            "Synthetic benchmark estimation when organiser CAL01/BLIND01/BLIND02 datasets are not supplied.",
            "Unknown cells are explicitly assigned high uncertainty (0.85) and are never marked confirmed burning.",
            "30-minute and 60-minute horizons use a heuristic noisy-OR spatial spread model, not a calibrated satellite ML model.",
        ],
    }


def _build_containment_recommendations(
    burning_prob: list[list[float]],
    uncertainty: list[list[float]],
    after_30m: list[list[float]],
    affected_prob: list[list[float]],
    units: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    candidates: list[tuple[float, int, int, float, float, float]] = []
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            expected_spread = max(0.0, after_30m[r][c] - affected_prob[r][c])
            p = burning_prob[r][c]
            u = uncertainty[r][c]
            if p < 0.25 and expected_spread < 0.25:
                continue
            score = 0.50 * p + 0.30 * expected_spread + 0.20 * u
            candidates.append((score, r, c, p, u, expected_spread))

    candidates.sort(key=lambda x: x[0], reverse=True)
    top = candidates[:5]
    available_units = [
        u for u in units
        if str(u.get("status", "")).lower() in {"available", "idle", "deployed"}
        and (u.get("cooldown_remaining", 0) or 0) == 0
    ]

    recs: list[dict[str, Any]] = []
    for idx, (score, r, c, p, u, spread) in enumerate(top):
        best_unit = None
        best_dist = None
        if available_units:
            def unit_dist(unit: dict[str, Any]) -> float:
                loc = unit.get("location") or {}
                ur = unit.get("row", loc.get("row", 0))
                uc = unit.get("col", loc.get("col", 0))
                return math.hypot(r - ur, c - uc) * CELL_SIZE_METERS

            best_unit = min(available_units, key=unit_dist)
            best_dist = round(unit_dist(best_unit), 1)
            available_units = [x for x in available_units if x is not best_unit]

        recs.append({
            "priority_rank": idx + 1,
            "row": r,
            "col": c,
            "priority_score": round(score, 3),
            "burning_probability": _clamp01(p),
            "expected_spread_30m": _clamp01(spread),
            "uncertainty": _clamp01(u),
            "recommended_unit_id": best_unit.get("unit_id") if best_unit else None,
            "travel_distance_meters": best_dist,
            "reason": (
                f"High composite risk ({score:.2f}) from burning probability {p:.2f}, "
                f"30m spread {spread:.2f}, and uncertainty {u:.2f}"
                + (f"; nearest ready unit {best_unit.get('unit_id')} ({best_dist} m)" if best_unit else "; no idle unit available")
            ),
        })
    return recs


def score_blackout_predictions(
    prob_grid: list[list[float]],
    ground_truth_positive: set[tuple[int, int]],
    *,
    threshold: float = 0.5,
) -> dict[str, Any]:
    """Compute Brier score, log loss, precision, and recall against supplied ground truth.

    Used for CAL01 / synthetic calibration scoring only — never run on blind labels
    before authorised checkpoint evaluation.
    """
    eps = 1e-6
    n = GRID_SIZE * GRID_SIZE
    brier_sum = 0.0
    logloss_sum = 0.0
    tp = fp = fn = 0
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            p_raw = float(prob_grid[r][c])
            p = max(eps, min(1.0 - eps, p_raw))
            y = 1.0 if (r, c) in ground_truth_positive else 0.0
            brier_sum += (p_raw - y) ** 2
            logloss_sum += -(y * math.log(p) + (1.0 - y) * math.log(1.0 - p))
            pred = p_raw >= threshold
            actual = y == 1.0
            if pred and actual:
                tp += 1
            elif pred and not actual:
                fp += 1
            elif not pred and actual:
                fn += 1
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    return {
        "n_cells": n,
        "positive_cells": len(ground_truth_positive),
        "threshold": threshold,
        "brier_score": round(brier_sum / n, 6),
        "log_loss": round(logloss_sum / n, 6),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


REQUIRED_PACKET_FIELDS = frozenset({
    "packet_id",
    "sensor_id",
    "row",
    "col",
    "event_step",
    "available_step",
    "reported_state",
    "confidence",
})
FORBIDDEN_BLIND_LABEL_FIELDS = frozenset({
    "ground_truth",
    "true_state",
    "label",
    "blind_label",
    "future_state",
})


def load_and_validate_packet_file(
    file_path: Path | str,
    *,
    dataset_label: str = "CAL01",
    allow_label_columns: bool = False,
) -> tuple[list[SensorPacket], dict[str, Any]]:
    """Load and validate an organiser BLACKOUT packet stream (CSV or JSON).

    Computes a SHA-256 provenance checksum, enforces required schema columns,
    and rejects files containing ground-truth / blind-label columns unless
    explicitly opted in for offline calibration scoring.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"BLACKOUT packet file not found: {path}")

    raw_bytes = path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    suffix = path.suffix.lower()

    if suffix == ".csv":
        text = raw_bytes.decode("utf-8")
        reader = csv.DictReader(text.splitlines())
        fieldnames = set(reader.fieldnames or [])
        rows = list(reader)
    elif suffix == ".json":
        parsed = json.loads(raw_bytes.decode("utf-8"))
        if isinstance(parsed, dict) and isinstance(parsed.get("packets"), list):
            rows = parsed["packets"]
        elif isinstance(parsed, list):
            rows = parsed
        else:
            raise ValueError("JSON packet file must contain a list or {'packets': [...]}.")
        fieldnames = set().union(*(r.keys() for r in rows if isinstance(r, dict))) if rows else set()
    else:
        raise ValueError(f"Unsupported BLACKOUT packet format: {suffix} (expected .csv or .json)")

    missing = sorted(REQUIRED_PACKET_FIELDS - fieldnames)
    if missing:
        raise ValueError(f"Missing required BLACKOUT packet columns: {missing}")

    detected_labels = sorted(FORBIDDEN_BLIND_LABEL_FIELDS & fieldnames)
    if detected_labels and not allow_label_columns:
        raise ValueError(
            f"Refusing to ingest packet file containing potential blind/ground-truth label columns: {detected_labels}"
        )

    packets: list[SensorPacket] = []
    skipped_invalid = 0
    for item in rows:
        if not isinstance(item, dict):
            skipped_invalid += 1
            continue
        try:
            temp_val = item.get("temperature_c")
            hum_val = item.get("humidity_pct")
            packets.append(
                SensorPacket(
                    packet_id=str(item["packet_id"]),
                    sensor_id=str(item["sensor_id"]),
                    row=int(item["row"]),
                    col=int(item["col"]),
                    event_step=int(item["event_step"]),
                    available_step=int(item["available_step"]),
                    reported_state=str(item["reported_state"]),
                    confidence=float(item["confidence"]),
                    temperature_c=float(temp_val) if temp_val not in (None, "") else None,
                    humidity_pct=float(hum_val) if hum_val not in (None, "") else None,
                )
            )
        except (KeyError, TypeError, ValueError):
            skipped_invalid += 1

    provenance = {
        "dataset_label": dataset_label,
        "source_path": str(path),
        "format": suffix.lstrip("."),
        "sha256": sha256,
        "bytes": len(raw_bytes),
        "raw_rows": len(rows),
        "loaded_packets": len(packets),
        "skipped_invalid_rows": skipped_invalid,
        "detected_label_columns": detected_labels,
        "is_official_organiser_dataset": dataset_label.upper() in {"CAL01", "BLIND01", "BLIND02"},
    }
    return packets, provenance


def build_synthetic_calibration_stream() -> list[SensorPacket]:
    """Deterministic synthetic packet stream demonstrating all BLACKOUT conditions."""
    return [
        # Healthy confirmations at step 0–2
        SensorPacket("PKT-001", "SNS-A1", 28, 28, event_step=0, available_step=0, reported_state="burning", confidence=0.92, temperature_c=420.0, humidity_pct=18.0),
        SensorPacket("PKT-002", "SNS-A1", 28, 29, event_step=1, available_step=1, reported_state="burning", confidence=0.88, temperature_c=390.0, humidity_pct=21.0),
        # Duplicate packet
        SensorPacket("PKT-002", "SNS-A1", 28, 29, event_step=1, available_step=2, reported_state="burning", confidence=0.88, temperature_c=390.0, humidity_pct=21.0),
        # Delayed packet (event at 0, arrives at 3)
        SensorPacket("PKT-003", "SNS-B2", 29, 28, event_step=0, available_step=3, reported_state="burning", confidence=0.76, temperature_c=310.0, humidity_pct=25.0),
        # Conflicting report at (28, 29) step 2
        SensorPacket("PKT-004", "SNS-C3", 28, 29, event_step=2, available_step=2, reported_state="unburned", confidence=0.55, temperature_c=42.0, humidity_pct=34.0),
        SensorPacket("PKT-005", "SNS-A1", 28, 29, event_step=2, available_step=2, reported_state="burning", confidence=0.86, temperature_c=405.0, humidity_pct=19.0),
        # Implausible temperature (rejected)
        SensorPacket("PKT-006", "SNS-D4", 30, 30, event_step=2, available_step=2, reported_state="burning", confidence=0.99, temperature_c=9999.0, humidity_pct=12.0),
        # Dropout sensor (last heard at step 0)
        SensorPacket("PKT-007", "SNS-E5", 24, 24, event_step=0, available_step=0, reported_state="unburned", confidence=0.81, temperature_c=29.0, humidity_pct=48.0),
        # Future-arriving packet (MUST be blocked at checkpoint <= 4)
        SensorPacket("PKT-008", "SNS-A1", 31, 31, event_step=4, available_step=7, reported_state="burning", confidence=0.95, temperature_c=480.0, humidity_pct=15.0),
        # Confirmed burned cell
        SensorPacket("PKT-009", "SNS-B2", 27, 27, event_step=2, available_step=3, reported_state="burned", confidence=0.90, temperature_c=95.0, humidity_pct=22.0),
    ]
