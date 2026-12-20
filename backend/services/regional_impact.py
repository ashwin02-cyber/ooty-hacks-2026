"""
Innovation Feature 2:
Intelligent Regional Impact Assessment & Emergency Action Recommendation Engine.

Design rules:
- Distinguishes strictly between:
  1. currently_affected (active burning or burned cells inside zone)
  2. predicted_affected (unburned cells inside zone with predicted spread prob >= threshold)
  3. potentially_vulnerable (nearby unburned cells within documented radius)
- NEVER fabricates population counts, casualty figures, or unverified GIS facts.
- Explicitly flags missing demographic, infrastructure, road, and smoke/AQ data.
- Every emergency action recommendation is traceable to actual simulation or
  prediction outputs via supporting_evidence.
- Public warnings and evacuation orders remain strictly under human authority.
"""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.config.settings import (
    CELL_SIZE_METERS,
    IMPACT_PREDICTED_PROB_THRESHOLD,
    IMPACT_VULNERABLE_RADIUS_CELLS,
)
from backend.simulation.fire_engine import FireEngine, FireState


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _min_distance(row: int, col: int, points: list[tuple[int, int]]) -> float:
    if not points:
        return float("inf")
    return min(math.hypot(row - pr, col - pc) for pr, pc in points)


class RegionalImpactEngine:
    """Explainable regional impact assessment & recommendation engine."""

    def __init__(
        self,
        simulation_id: str,
        fire_engine: FireEngine,
        *,
        zones: Optional[list[dict[str, Any]]] = None,
        vulnerable_radius_cells: float = IMPACT_VULNERABLE_RADIUS_CELLS,
        predicted_prob_threshold: float = IMPACT_PREDICTED_PROB_THRESHOLD,
    ):
        self.simulation_id = simulation_id
        self.fire_engine = fire_engine
        self.zones: list[dict[str, Any]] = list(zones) if zones else []
        self.vulnerable_radius_cells = float(vulnerable_radius_cells)
        self.predicted_prob_threshold = float(predicted_prob_threshold)

        self.latest_assessment: Optional[dict[str, Any]] = None
        self.recommendations: dict[str, dict[str, Any]] = {}

    def assess(
        self,
        *,
        incident_id: Optional[str] = None,
        risk_grid: Optional[list[list[float]]] = None,
        prediction_source: str = "simulation_engine_estimate",
        spread_direction: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Run a full evidence-backed regional impact assessment."""
        inc_id = incident_id or f"INC-{self.simulation_id}"
        grid = self.fire_engine.grid_manager
        metrics = self.fire_engine.get_metrics()
        burning_cells = self.fire_engine.get_active_burning_cells()

        if risk_grid is None and self.fire_engine.enable_propagation:
            risk_grid = self.fire_engine.estimate_next_step_risk_grid()

        currently_affected_zones: list[dict[str, Any]] = []
        predicted_affected_zones: list[dict[str, Any]] = []
        potentially_vulnerable_zones: list[dict[str, Any]] = []
        all_zone_reports: list[dict[str, Any]] = []

        new_recommendations: list[dict[str, Any]] = []

        for zone in self.zones:
            r0, r1 = max(0, int(zone["row_start"])), min(grid.rows - 1, int(zone["row_end"]))
            c0, c1 = max(0, int(zone["col_start"])), min(grid.cols - 1, int(zone["col_end"]))

            burning_in_zone = 0
            burned_in_zone = 0
            pred_threat_cells = 0
            max_prob = 0.0
            total_zone_cells = max(1, (r1 - r0 + 1) * (c1 - c0 + 1))

            for r in range(r0, r1 + 1):
                for c in range(c0, c1 + 1):
                    st = grid.get_cell(r, c).state
                    if st == FireState.BURNING.value:
                        burning_in_zone += 1
                    elif st == FireState.BURNED.value:
                        burned_in_zone += 1
                    elif st == FireState.UNBURNED.value and risk_grid is not None:
                        p = float(risk_grid[r][c])
                        if p > max_prob:
                            max_prob = p
                        if p >= self.predicted_prob_threshold:
                            pred_threat_cells += 1

            # Distance from zone centroid/nearest corner to burning cells
            min_fire_dist = float("inf")
            if burning_cells:
                for br, bc in burning_cells:
                    cr = min(max(br, r0), r1)
                    cc = min(max(bc, c0), c1)
                    d = math.hypot(br - cr, bc - cc)
                    if d < min_fire_dist:
                        min_fire_dist = d

            # Strict classification
            if burning_in_zone > 0 or burned_in_zone > 0:
                classification = "currently_affected"
            elif pred_threat_cells > 0:
                classification = "predicted_affected"
            elif burning_cells and min_fire_dist <= self.vulnerable_radius_cells:
                classification = "potentially_vulnerable"
            else:
                classification = "unaffected"

            # Consequence analysis (explicitly honest about missing real-world datasets)
            cat = str(zone.get("category", "forest"))
            is_demo_zone = bool(zone.get("is_demo_metadata", True))

            consequences: dict[str, Any] = {
                "environmental": {
                    "data_status": "simulated_grid",
                    "active_burning_ha": round(burning_in_zone * 1.0, 2),
                    "burned_ha": round(burned_in_zone * 1.0, 2),
                    "predicted_threatened_ha": round(pred_threat_cells * 1.0, 2),
                    "affected_fraction": round(
                        (burning_in_zone + burned_in_zone) / total_zone_cells, 4
                    ),
                },
                "human_and_residential": (
                    {
                        "data_status": "demo_label_only_incomplete_demographics",
                        "residential_zone_flagged": True,
                        "population_count": None,
                        "evacuation_assessment_required": classification in (
                            "currently_affected",
                            "predicted_affected",
                        ),
                        "note": (
                            "Zone carries a demonstration residential label. Verified "
                            "population density and demographic vulnerability data are unavailable "
                            "and are NOT fabricated."
                        ),
                    }
                    if "residential" in cat
                    else {
                        "data_status": "not_applicable_or_unavailable",
                        "residential_zone_flagged": False,
                        "population_count": None,
                    }
                ),
                "infrastructure": (
                    {
                        "data_status": "demo_label_only_incomplete_gis",
                        "infrastructure_zone_flagged": True,
                        "road_accessibility": "unverified_no_road_graph",
                        "note": (
                            "Zone carries a demonstration infrastructure label. Verified "
                            "asset criticality, power/comms links, and road graph data are unavailable."
                        ),
                    }
                    if "infrastructure" in cat or "road" in cat
                    else {
                        "data_status": "incomplete_no_verified_gis",
                        "infrastructure_zone_flagged": False,
                        "road_accessibility": "unverified_no_road_graph",
                    }
                ),
                "smoke_and_air_quality": {
                    "data_status": "unmodelled",
                    "note": (
                        "Smoke dispersion and PM2.5 air-quality impact are not modelled because "
                        "required emission factors and atmospheric boundary-layer data are unavailable."
                    ),
                },
            }

            zone_report = {
                "region_id": zone["region_id"],
                "name": zone["name"],
                "category": cat,
                "is_demo_metadata": is_demo_zone,
                "bounds": {
                    "row_start": r0,
                    "row_end": r1,
                    "col_start": c0,
                    "col_end": c1,
                },
                "priority_weight": zone.get("priority_weight", 0.5),
                "classification": classification,
                "burning_cells": burning_in_zone,
                "burned_cells": burned_in_zone,
                "predicted_threat_cells": pred_threat_cells,
                "max_predicted_spread_probability": round(max_prob, 4),
                "distance_to_active_fire_cells": (
                    round(min_fire_dist, 2) if math.isfinite(min_fire_dist) else None
                ),
                "distance_to_active_fire_meters": (
                    round(min_fire_dist * CELL_SIZE_METERS, 1)
                    if math.isfinite(min_fire_dist)
                    else None
                ),
                "consequences": consequences,
            }
            all_zone_reports.append(zone_report)

            if classification == "currently_affected":
                currently_affected_zones.append(zone_report)
            elif classification == "predicted_affected":
                predicted_affected_zones.append(zone_report)
            elif classification == "potentially_vulnerable":
                potentially_vulnerable_zones.append(zone_report)

            # Generate explainable, evidence-traceable recommendations
            rec = self._build_recommendation_for_zone(
                inc_id=inc_id,
                zone_report=zone_report,
                prediction_source=prediction_source,
                spread_direction=spread_direction,
            )
            if rec is not None:
                new_recommendations.append(rec)

        # Overall severity based strictly on simulation state & threatened zones
        if any(z["classification"] == "currently_affected" and ("residential" in z["category"] or "infrastructure" in z["category"]) for z in all_zone_reports):
            overall_severity = "CRITICAL"
        elif any(z["classification"] == "predicted_affected" and ("residential" in z["category"] or "infrastructure" in z["category"]) for z in all_zone_reports):
            overall_severity = "HIGH"
        elif currently_affected_zones or metrics["total_burning_cells"] >= 10:
            overall_severity = "HIGH"
        elif predicted_affected_zones or metrics["total_burning_cells"] > 0:
            overall_severity = "MODERATE"
        else:
            overall_severity = "LOW"

        # Add incident-level resource recommendation if fire is actively expanding
        if metrics["total_burning_cells"] >= 8:
            act_id = f"REC-{uuid.uuid4().hex[:8].upper()}"
            inc_rec = {
                "action_id": act_id,
                "incident_id": inc_id,
                "region_id": "INCIDENT-WIDE",
                "priority": "HIGH" if metrics["total_burning_cells"] >= 15 else "MODERATE",
                "recommended_action": "Request multi-station personnel reinforcement assessment",
                "reason": (
                    f"{metrics['total_burning_cells']} active burning cells "
                    f"({metrics['total_burned_area_hectares']:.1f} ha burned) exceed single-team buffer."
                ),
                "supporting_evidence": {
                    "current_step": metrics["current_step"],
                    "elapsed_minutes": metrics["elapsed_minutes"],
                    "total_burning_cells": metrics["total_burning_cells"],
                    "total_burned_area_hectares": metrics["total_burned_area_hectares"],
                    "spread_direction": spread_direction,
                },
                "expected_benefit": "Reduces perimeter containment delay and firefighter fatigue risk.",
                "potential_consequence_if_delayed": (
                    "Rapid perimeter expansion may overwhelm nearest-station capacity."
                ),
                "authority_note": "Decision support only — human operator approval required for dispatch.",
                "status": "proposed",
                "updated_by": None,
                "created_at": _utc_now(),
            }
            new_recommendations.append(inc_rec)

        # Upsert recommendations (avoid duplicate active proposals for same region + action)
        existing_keys = {
            (r["incident_id"], r["region_id"], r["recommended_action"]): r
            for r in self.recommendations.values()
        }
        for rec in new_recommendations:
            key = (rec["incident_id"], rec["region_id"], rec["recommended_action"])
            if key in existing_keys:
                prev = existing_keys[key]
                prev["priority"] = rec["priority"]
                prev["reason"] = rec["reason"]
                prev["supporting_evidence"] = rec["supporting_evidence"]
            else:
                self.recommendations[rec["action_id"]] = rec
                existing_keys[key] = rec

        assessment = {
            "assessment_id": f"IMP-{uuid.uuid4().hex[:8].upper()}",
            "simulation_id": self.simulation_id,
            "incident_id": inc_id,
            "step": metrics["current_step"],
            "elapsed_minutes": metrics["elapsed_minutes"],
            "overall_severity": overall_severity,
            "prediction_source": prediction_source,
            "thresholds": {
                "vulnerable_radius_cells": self.vulnerable_radius_cells,
                "predicted_prob_threshold": self.predicted_prob_threshold,
            },
            "data_completeness_notice": (
                "Environmental cell burn states are simulated. Population demographics, "
                "verified critical infrastructure assets, road-network accessibility graphs, "
                "and smoke/PM2.5 dispersion are unavailable or demonstration-labelled only."
            ),
            "summary": {
                "total_burning_cells": metrics["total_burning_cells"],
                "total_burned_cells": metrics["total_burned_cells"],
                "total_burned_area_hectares": metrics["total_burned_area_hectares"],
                "currently_affected_count": len(currently_affected_zones),
                "predicted_affected_count": len(predicted_affected_zones),
                "potentially_vulnerable_count": len(potentially_vulnerable_zones),
            },
            "currently_affected_regions": currently_affected_zones,
            "predicted_affected_regions": predicted_affected_zones,
            "potentially_vulnerable_regions": potentially_vulnerable_zones,
            "all_regions": all_zone_reports,
            "recommendations": self.list_recommendations(),
            "authority_disclaimer": (
                "Evacuation orders, public warnings, and emergency commands remain strictly "
                "under the authority of authorised emergency officials. This platform provides "
                "explainable decision support only."
            ),
            "created_at": _utc_now(),
        }
        self.latest_assessment = assessment
        return assessment

    def _build_recommendation_for_zone(
        self,
        *,
        inc_id: str,
        zone_report: dict[str, Any],
        prediction_source: str,
        spread_direction: Optional[dict[str, Any]],
    ) -> Optional[dict[str, Any]]:
        cls = zone_report["classification"]
        if cls == "unaffected":
            return None

        cat = zone_report["category"]
        name = zone_report["name"]
        rid = zone_report["region_id"]

        evidence = {
            "classification": cls,
            "burning_cells": zone_report["burning_cells"],
            "burned_cells": zone_report["burned_cells"],
            "predicted_threat_cells": zone_report["predicted_threat_cells"],
            "max_predicted_spread_probability": zone_report["max_predicted_spread_probability"],
            "distance_to_active_fire_meters": zone_report["distance_to_active_fire_meters"],
            "prediction_source": prediction_source,
            "spread_direction": spread_direction,
            "is_demo_metadata": zone_report["is_demo_metadata"],
        }

        if cls == "currently_affected":
            if "residential" in cat:
                priority = "CRITICAL"
                action = "Request authorised evacuation assessment and public warning review"
                reason = (
                    f"{name} has {zone_report['burning_cells']} active burning cell(s) and "
                    f"{zone_report['burned_cells']} burned cell(s)."
                )
                benefit = "Supports timely civilian safety verification under official authority."
                consequence = "Delayed official assessment could increase human exposure risk."
            elif "infrastructure" in cat:
                priority = "CRITICAL"
                action = "Prioritise firefighting unit deployment to protect utility sector"
                reason = (
                    f"{name} has {zone_report['burning_cells']} burning cell(s) and "
                    f"{zone_report['burned_cells']} burned cell(s)."
                )
                benefit = "Reduces risk of essential service disruption."
                consequence = "Escalation may disrupt utility/communications continuity."
            else:
                priority = "HIGH"
                action = "Deploy available firefighting units along active flank"
                reason = (
                    f"{name} has {zone_report['burning_cells']} burning cell(s) "
                    f"({zone_report['burned_cells']} ha already burned)."
                )
                benefit = "Contains active spread and limits further vegetation/habitat loss."
                consequence = "Continued spread increases burned area and threat to adjacent sectors."
        elif cls == "predicted_affected":
            if "residential" in cat or "infrastructure" in cat:
                priority = "HIGH"
                action = "Prepare authorised public warning & pre-position containment units"
                reason = (
                    f"{zone_report['predicted_threat_cells']} unburned cell(s) in {name} exceed "
                    f"spread probability threshold {self.predicted_prob_threshold:.2f} "
                    f"(max p={zone_report['max_predicted_spread_probability']:.2f})."
                )
                benefit = "Improves lead time before flame front arrival."
                consequence = "Reactive response after ignition reduces containment options."
            else:
                priority = "MODERATE"
                action = "Pre-position units and establish defensive line monitoring"
                reason = (
                    f"Predicted risk reaches {zone_report['max_predicted_spread_probability']:.2f} "
                    f"across {zone_report['predicted_threat_cells']} cell(s) in {name}."
                )
                benefit = "Slows transition into high-value adjacent sectors."
                consequence = "Unmonitored spread may enter this zone within 1-2 simulation steps."
        else:  # potentially_vulnerable
            priority = "LOW"
            action = "Monitor neighbouring perimeter and verify resource readiness"
            reason = (
                f"Active fire is {zone_report['distance_to_active_fire_meters']:.0f}m from {name} "
                f"(within {self.vulnerable_radius_cells:.0f}-cell monitoring threshold)."
            )
            benefit = "Maintains situational awareness if wind shifts toward this sector."
            consequence = "Sudden wind shift could rapidly elevate exposure without preparation."

        return {
            "action_id": f"REC-{uuid.uuid4().hex[:8].upper()}",
            "incident_id": inc_id,
            "region_id": rid,
            "priority": priority,
            "recommended_action": action,
            "reason": reason,
            "supporting_evidence": evidence,
            "expected_benefit": benefit,
            "potential_consequence_if_delayed": consequence,
            "authority_note": "Decision support only — authorised emergency officials retain command.",
            "status": "proposed",
            "updated_by": None,
            "created_at": _utc_now(),
        }

    def list_recommendations(self) -> list[dict[str, Any]]:
        order = {"CRITICAL": 0, "HIGH": 1, "MODERATE": 2, "LOW": 3}
        return sorted(
            self.recommendations.values(),
            key=lambda r: (order.get(r["priority"], 9), r["created_at"]),
        )

    def update_recommendation_status(
        self,
        action_id: str,
        status: str,
        updated_by: str = "authorized_operator",
    ) -> dict[str, Any]:
        rec = self.recommendations.get(action_id)
        if rec is None:
            raise ValueError(f"Unknown recommendation '{action_id}'")
        if status not in ("proposed", "acknowledged", "escalated", "dismissed"):
            raise ValueError("Invalid recommendation status")
        rec["status"] = status
        rec["updated_by"] = updated_by
        return rec
