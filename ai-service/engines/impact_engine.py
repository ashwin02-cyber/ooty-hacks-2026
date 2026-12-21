"""
Mission 01 (The Fireline) — Regional Impact Assessment Engine.

Evaluates confirmed fire overlap (BURNING / BURNED cells), predicted threat
overlap (explicitly labeled as threat, not confirmed damage), and unclassified
cells when prediction data is unavailable. Never fabricates population,
buildings, roads, casualties, or infrastructure damage, and never makes
evacuation or dispatch decisions.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from schemas.fire_assessment import (
    RegionalExposureClass,
    RegionalImpactRequest,
    RegionalImpactResult,
    RegionDefinition,
    RegionImpactAssessment,
)
from simulation.wildfire import CELL_AREA_HA, CellState


class RegionalImpactEngine:
    """Deterministic evidence-based regional impact & threat assessment engine."""

    def assess(self, request: RegionalImpactRequest) -> RegionalImpactResult:
        """Assess fire-affected and predicted-threatened overlap across regions."""
        grid = np.asarray(request.fire_grid, dtype=np.int8)
        grid_burning = int(np.sum(grid == int(CellState.BURNING)))
        grid_burned = int(np.sum(grid == int(CellState.BURNED)))
        grid_affected_ha = round((grid_burning + grid_burned) * CELL_AREA_HA, 4)

        if request.predicted_threatened_cells is None:
            predicted_status = "MISSING"
            threat_set: set[tuple[int, int]] | None = None
            predicted_count: int | None = None
        elif len(request.predicted_threatened_cells) == 0:
            predicted_status = "EMPTY"
            threat_set = set()
            predicted_count = 0
        else:
            predicted_status = "AVAILABLE"
            threat_set = set(request.predicted_threatened_cells)
            predicted_count = len(threat_set)

        missing_data: list[str] = []
        limitations: list[str] = [
            "Predicted threat overlap indicates potential future exposure, not confirmed physical damage.",
            "Underlying wildfire simulation is not scientifically validated.",
        ]

        if predicted_status == "MISSING":
            missing_data.append("predicted_threatened_cells")
            limitations.append(
                "Predicted spread cells were not provided; unburned region cells remain UNCLASSIFIED."
            )
        if request.environment is None:
            missing_data.append("environment")

        region_assessments: list[RegionImpactAssessment] = []
        any_missing_assets = False
        any_unverified_demo_assets = False
        any_incomplete_asset_values = False

        if not request.regions:
            missing_data.append("regions")
            limitations.append(
                "No region definitions were provided; regional impact breakdown is incomplete."
            )
        else:
            for region in request.regions:
                assessment = self._assess_region(
                    region=region,
                    grid=grid,
                    threat_set=threat_set,
                    predicted_status=predicted_status,
                )
                if not assessment.asset_assessment_complete:
                    any_missing_assets = True
                    if (
                        "DEMO_ASSET_METADATA_UNVERIFIED" in assessment.reason_codes
                        or "UNVERIFIED_ASSET_DATA" in assessment.reason_codes
                    ):
                        any_unverified_demo_assets = True
                    if "ASSET_DATA_INCOMPLETE_VALUES" in assessment.reason_codes:
                        any_incomplete_asset_values = True
                region_assessments.append(assessment)

        if any_missing_assets:
            missing_data.append("regional_asset_data")
            if any_unverified_demo_assets:
                missing_data.append("verified_regional_asset_data")
                limitations.append(
                    "One or more regions contain demonstration/unverified asset metadata only; "
                    "demo metadata does not qualify as verified real-world asset data."
                )
            elif any_incomplete_asset_values:
                limitations.append(
                    "One or more regions contain null, empty, or non-finite asset values; "
                    "asset-level impact assessment is incomplete and no asset figures were fabricated."
                )
            else:
                limitations.append(
                    "One or more regions lack asset metadata (population, buildings, or infrastructure); "
                    "asset-level impact assessment is incomplete and no asset figures were fabricated."
                )

        completeness = "COMPLETE" if not missing_data else "INCOMPLETE"

        return RegionalImpactResult(
            incident_id=request.incident_id,
            simulation_step=request.simulation_step,
            grid_burning_cells_count=grid_burning,
            grid_burned_cells_count=grid_burned,
            grid_affected_area_ha=grid_affected_ha,
            predicted_threat_status=predicted_status,
            predicted_threatened_cells_count=predicted_count,
            region_assessments=region_assessments,
            assessment_completeness=completeness,
            missing_data=missing_data,
            limitations=limitations,
        )

    @staticmethod
    def _has_meaningful_asset_value(value: Any) -> bool:
        """Return False for null, empty strings, empty collections, or non-finite floats."""
        if value is None:
            return False
        if isinstance(value, bool):
            return True
        if isinstance(value, (int, float)):
            return math.isfinite(float(value))
        if isinstance(value, str):
            return bool(value.strip())
        if isinstance(value, (list, tuple, set)):
            return len(value) > 0 and all(
                RegionalImpactEngine._has_meaningful_asset_value(item)
                for item in value
            )
        if isinstance(value, dict):
            return len(value) > 0 and all(
                RegionalImpactEngine._has_meaningful_asset_value(item)
                for item in value.values()
            )
        return True

    @staticmethod
    def _assess_region(
        *,
        region: RegionDefinition,
        grid: np.ndarray,
        threat_set: set[tuple[int, int]] | None,
        predicted_status: str,
    ) -> RegionImpactAssessment:
        unique_cells = list(dict.fromkeys(region.cells))
        total_cells = len(unique_cells)

        burning_count = 0
        burned_count = 0
        threatened_count = 0
        unclassified_count = 0
        unthreatened_count = 0

        for r, c in unique_cells:
            state = int(grid[r, c])
            if state == int(CellState.BURNING):
                burning_count += 1
            elif state == int(CellState.BURNED):
                burned_count += 1
            else:
                # UNBURNED cell
                if threat_set is None:
                    unclassified_count += 1
                elif (r, c) in threat_set:
                    threatened_count += 1
                else:
                    unthreatened_count += 1

        affected_count = burning_count + burned_count
        affected_area_ha = round(affected_count * CELL_AREA_HA, 4)
        threatened_area_ha = round(threatened_count * CELL_AREA_HA, 4)

        evidence: list[str] = []
        reasons: list[str] = []

        if burning_count > 0:
            reasons.append("REGION_OVERLAPS_BURNING_CELLS")
            evidence.append(f"{burning_count} cell(s) are currently BURNING.")
        if burned_count > 0:
            reasons.append("REGION_OVERLAPS_BURNED_CELLS")
            evidence.append(f"{burned_count} cell(s) are already BURNED.")
        if threatened_count > 0:
            reasons.append("REGION_OVERLAPS_PREDICTED_THREAT")
            evidence.append(
                f"{threatened_count} unburned cell(s) overlap predicted threat zone "
                "(threat only, not confirmed damage)."
            )

        if affected_count > 0:
            affected_ratio = affected_count / total_cells
            if affected_ratio >= 0.5:
                classification = RegionalExposureClass.EXTENSIVELY_AFFECTED
            else:
                classification = RegionalExposureClass.PARTIALLY_AFFECTED
        elif threatened_count > 0:
            classification = RegionalExposureClass.THREATENED
        elif predicted_status == "MISSING":
            classification = RegionalExposureClass.INDETERMINATE
            reasons.append("PREDICTED_SPREAD_UNAVAILABLE")
            evidence.append(
                f"0 cells are burning/burned; {unclassified_count} unburned cell(s) cannot be "
                "classified because predicted spread data is unavailable."
            )
        else:
            classification = RegionalExposureClass.NONE
            reasons.append("NO_FIRE_OR_THREAT_OVERLAP")
            evidence.append("0 cells overlap active fire, burned cells, or predicted threat zone.")

        descriptive_only_keys = {
            "name",
            "notes",
            "description",
            "is_demo_metadata",
            "source",
            "data_source",
            "verified",
        }
        asset_data = region.asset_data
        asset_value_keys = (
            [k for k in asset_data.keys() if k not in descriptive_only_keys]
            if asset_data
            else []
        )
        if not asset_data or not isinstance(asset_data, dict):
            asset_complete = False
            reasons.append("ASSET_DATA_UNAVAILABLE")
            evidence.append(
                "Regional asset data (population/buildings/infrastructure) unavailable; "
                "asset impact assessment is incomplete."
            )
        elif asset_data.get("is_demo_metadata") is True:
            asset_complete = False
            reasons.append("DEMO_ASSET_METADATA_UNVERIFIED")
            evidence.append(
                "Region carries demonstration metadata only (is_demo_metadata=true); "
                "unverified demo metadata does not qualify as verified real-world asset data."
            )
        elif not asset_value_keys:
            asset_complete = False
            reasons.append("ASSET_DATA_UNAVAILABLE")
            evidence.append(
                "Regional asset metadata contains only descriptive fields with no "
                "verified asset attributes; asset impact assessment is incomplete."
            )
        elif not all(
            RegionalImpactEngine._has_meaningful_asset_value(asset_data[k])
            for k in asset_value_keys
        ):
            asset_complete = False
            reasons.append("ASSET_DATA_INCOMPLETE_VALUES")
            evidence.append(
                "One or more regional asset fields are null, empty, or non-finite; "
                "asset impact assessment is incomplete."
            )
        elif asset_data.get("verified") is not True:
            asset_complete = False
            reasons.append("UNVERIFIED_ASSET_DATA")
            evidence.append(
                "Regional asset data is not explicitly verified (verified must be boolean True); "
                "asset impact assessment is incomplete."
            )
        else:
            asset_complete = True

        return RegionImpactAssessment(
            region_id=region.region_id,
            region_type=region.region_type,
            total_cells=total_cells,
            already_affected_cells_count=affected_count,
            burning_cells_count=burning_count,
            burned_cells_count=burned_count,
            already_affected_area_ha=affected_area_ha,
            currently_threatened_cells_count=threatened_count,
            currently_threatened_area_ha=threatened_area_ha,
            unclassified_cells_count=unclassified_count,
            unthreatened_cells_count=unthreatened_count,
            exposure_classification=classification,
            asset_assessment_complete=asset_complete,
            supporting_evidence=evidence,
            reason_codes=reasons,
        )
