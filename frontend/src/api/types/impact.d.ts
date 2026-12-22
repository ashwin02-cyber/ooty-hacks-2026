/**
 * FIRELINE — Regional Impact Assessment & Recommendations Contract Types
 *
 * Verified against backend/services/regional_impact.py,
 * ai-service/schemas/fire_assessment.py, and
 * docs-and-assets/fireline_frontend_integration_contract.md.
 */

import type { SeverityLevel, UnconfirmedPayload } from './common'

export type ZoneClassification =
  | 'currently_affected'
  | 'predicted_affected'
  | 'potentially_vulnerable'
  | 'unaffected'

export interface ZoneBounds {
  row_start: number
  row_end: number
  col_start: number
  col_end: number
}

export interface ZoneConsequences {
  environmental: {
    data_status: string
    active_burning_ha: number
    burned_ha: number
    predicted_threatened_ha: number
    affected_fraction: number
  }
  human_and_residential: {
    data_status: string
    residential_zone_flagged: boolean
    population_count: number | null
    evacuation_assessment_required?: boolean
    note?: string
  }
  infrastructure: {
    data_status: string
    infrastructure_zone_flagged: boolean
    road_accessibility: string
    note?: string
  }
  smoke_and_air_quality: {
    data_status: string
    note: string
  }
}

export interface ZoneReport {
  region_id: string
  name: string
  category: string
  is_demo_metadata: boolean
  bounds: ZoneBounds
  priority_weight: number
  classification: ZoneClassification
  burning_cells: number
  burned_cells: number
  predicted_threat_cells: number
  max_predicted_spread_probability: number
  distance_to_active_fire_cells: number | null
  distance_to_active_fire_meters: number | null
  consequences: ZoneConsequences
}

export interface BackendImpactAssessment {
  assessment_id: string
  simulation_id: string
  incident_id: string
  step: number
  elapsed_minutes: number
  overall_severity: SeverityLevel
  prediction_source: string
  thresholds: {
    vulnerable_radius_cells: number
    predicted_prob_threshold: number
  }
  data_completeness_notice: string
  summary: {
    total_burning_cells: number
    total_burned_cells: number
    total_burned_area_hectares: number
    currently_affected_count: number
    predicted_affected_count: number
    potentially_vulnerable_count: number
  }
  currently_affected_regions: ZoneReport[]
  predicted_affected_regions: ZoneReport[]
  potentially_vulnerable_regions: ZoneReport[]
  all_regions: ZoneReport[]
  recommendations: UnconfirmedPayload[]
  authority_disclaimer: string
  created_at: string
}

export interface BackendImpactResponse {
  ok: boolean
  data: BackendImpactAssessment
}

export type AiRegionalImpactAggregateStatus =
  | 'available'
  | 'unavailable'
  | 'error'
  | 'not_applicable'
  | 'not_run'

export type RegionalExposureClass =
  | 'NONE'
  | 'THREATENED'
  | 'PARTIALLY_AFFECTED'
  | 'EXTENSIVELY_AFFECTED'
  | 'INDETERMINATE'

export interface RegionImpactAssessment {
  region_id: string
  region_type: 'RESIDENTIAL' | 'ENVIRONMENTAL' | 'INFRASTRUCTURE' | 'OTHER' | string
  total_cells: number
  already_affected_cells_count: number
  burning_cells_count: number
  burned_cells_count: number
  already_affected_area_ha: number
  currently_threatened_cells_count: number
  currently_threatened_area_ha: number
  unclassified_cells_count: number
  unthreatened_cells_count: number
  exposure_classification: RegionalExposureClass
  asset_assessment_complete: boolean
  supporting_evidence: string[]
  reason_codes: string[]
}

export interface RegionalImpactResult {
  incident_id: string
  simulation_step: number
  grid_burning_cells_count: number
  grid_burned_cells_count: number
  grid_affected_area_ha: number
  predicted_threat_status: 'AVAILABLE' | 'EMPTY' | 'MISSING' | string
  predicted_threatened_cells_count: number | null
  region_assessments: RegionImpactAssessment[]
  assessment_completeness: 'COMPLETE' | 'INCOMPLETE' | string
  missing_data: string[]
  limitations: string[]
}

export interface AiRegionalImpactEnvelope {
  available: boolean
  status: 'ok' | 'timeout' | 'unavailable' | 'error' | 'invalid_input' | 'invalid_output'
  error: string | null
  assessment: RegionalImpactResult | null
  meta?: {
    model: string | null
    device: string | null
    processing_time_ms: number
  }
  source?: string
  fetched_at?: string
}

export type SimulationImpactResponse = BackendImpactResponse
export type BackendRecommendationStatus =
  | 'proposed'
  | 'acknowledged'
  | 'escalated'
  | 'dismissed'

export interface BackendRecommendationItem {
  action_id: string
  incident_id: string
  region_id: string
  priority: SeverityLevel
  recommended_action: string
  reason: string
  supporting_evidence: Record<string, unknown>
  expected_benefit: string
  potential_consequence_if_delayed: string
  authority_note: string
  status: BackendRecommendationStatus
  updated_by: string | null
  created_at: string
}

export interface SimulationRecommendationsResponse {
  ok: boolean
  data: BackendRecommendationItem[]
  meta?: {
    count: number
  }
}

export interface UpdateRecommendationStatusRequest {
  status: BackendRecommendationStatus
  updated_by?: string
}

export interface UpdateRecommendationStatusResponse {
  ok: boolean
  data: BackendRecommendationItem
}
