/**
 * FIRELINE — Simulation Lifecycle & Grid Data Contract Types
 * Verified against backend/schemas/simulation.py, backend/services/orchestrator.py,
 * and docs-and-assets/fireline_frontend_integration_contract.md (commit 6f7f04c).
 */

import type {
  ConfirmedCellResolutionMeters,
  ConfirmedFireState,
  ConfirmedGridSize,
  UnconfirmedPayload,
} from './common'
import type { AiRegionalImpactAggregateStatus, AiRegionalImpactEnvelope } from './impact'

export type BackendFireState = ConfirmedFireState | 'uninitialized'
export type BackendRiskLevel = 'none' | 'low' | 'moderate' | 'high' | 'critical'
export type BackendSimulationStatusString = 'created' | 'running' | 'paused' | 'completed'

export interface CreateSimulationRequest {
  simulation_id: string
  seed?: number
  scenario_name?: string
  wind_speed?: number
  wind_direction_degrees?: number
  moisture_base?: number
  vegetation_base?: number
  initial_ignition_row?: number | null
  initial_ignition_col?: number | null
  load_demo_assets?: boolean
}

export interface StepSimulationRequest {
  auto_respond?: boolean
  allow_auto_start?: boolean
  refresh_ai?: boolean
}

export interface FireMetricsPayload {
  current_step: number
  elapsed_minutes: number
  total_burning_cells: number
  total_burned_cells: number
  total_burned_area_hectares: number
  total_unburned_cells: number
  total_non_fuel_cells: number
  peak_burning_cells: number
  suppressed_cells: number
  containment_time_minutes: number | null
  ever_ignited: boolean
  resource_consumed?: number
}

export interface SimulationStatus {
  simulation_id: string
  status: BackendSimulationStatusString
  is_running: boolean
  is_completed: boolean
  current_step: number
  elapsed_minutes: number
  seed: number
  scenario_name: string
  data_source: string
  is_demo: boolean
  geography_note: string | null
  grid: {
    rows: ConfirmedGridSize
    cols: ConfirmedGridSize
    total_cells: number
    cell_size_meters: ConfirmedCellResolutionMeters
  }
  fire_metrics: FireMetricsPayload
  team_status: {
    total_units: number
    available_units: number
    deployed_units: number
    refilling_units: number
    cooldown_units: number
  }
  alerts_count: number
  unacknowledged_alerts: number
  created_at: string
}

export interface GridCellSnapshot {
  row: number
  col: number
  fire_state: BackendFireState
  predicted_spread_probability: number
  risk_level: BackendRiskLevel
  elevation_m: number
  slope_degrees: number
  vegetation_density: number
  moisture: number
  wind_speed: number
  wind_direction_degrees: number
}

export interface SimulationGridResponse {
  simulation_id: string
  current_step: number
  elapsed_minutes: number
  prediction_source: string
  data_source: string
  is_demo: boolean
  metadata: {
    rows: ConfirmedGridSize
    cols: ConfirmedGridSize
    cell_size_meters: ConfirmedCellResolutionMeters
    crs: string | null
    origin: unknown
    geography_note: string | null
    zones: unknown[]
    ignition_points: Array<{ row: number; col: number }>
  }
  cells: GridCellSnapshot[]
}

export interface ChangedCellDelta {
  row: number
  col: number
  fire_state: BackendFireState
  suppressed?: boolean
}

export type AiExposureAggregateStatus =
  | 'available'
  | 'partial'
  | 'unavailable'
  | 'error'
  | 'not_applicable'
  | 'not_run'

export type AiExposureItemStatus =
  | 'ok'
  | 'timeout'
  | 'unavailable'
  | 'error'
  | 'invalid_input'
  | 'invalid_output'

export interface FirefighterExposureResult {
  incident_id: string
  simulation_step: number
  firefighter_id: string
  station_id: string | null
  firefighter_row: number
  firefighter_col: number
  firefighter_cell_state: 'UNBURNED' | 'BURNING' | 'BURNED' | string
  in_active_fire: boolean
  in_burned_cell: boolean
  nearest_active_fire_distance_m: number | null
  nearest_active_fire_cell: [number, number] | null
  predicted_threat_status: 'AVAILABLE' | 'EMPTY' | 'MISSING' | string
  intersects_predicted_threat: boolean | null
  wind_speed_mps: number | null
  wind_direction_deg: number | null
  wind_alignment: number | null
  is_downwind_of_fire: boolean | null
  exposure_severity: 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL'
  heuristic_score: number
  score_type: 'HEURISTIC_RULE_BASED' | string
  is_calibrated_probability: boolean
  reason_codes: string[]
  recommended_precaution: string
  assessment_completeness: 'COMPLETE' | 'PARTIAL' | string
  missing_data: string[]
  limitations: string[]
}

export interface FirefighterExposureEnvelope {
  available: boolean
  status: AiExposureItemStatus
  error: string | null
  assessment: FirefighterExposureResult | null
  meta?: {
    model: string | null
    device: string | null
    processing_time_ms: number
  }
  source?: string
  fetched_at?: string
}

export interface AiAssessmentsPayload {
  status: {
    exposure: AiExposureAggregateStatus
    impact: AiRegionalImpactAggregateStatus
  }
  exposure: Record<string, FirefighterExposureEnvelope>
  regional_impact: AiRegionalImpactEnvelope | null
}

export interface SimulationStepResponse {
  simulation_id: string
  current_step: number
  elapsed_minutes: number
  is_running: boolean
  is_completed: boolean
  fire_metrics: FireMetricsPayload
  changed_cells: ChangedCellDelta[]
  allocation: unknown
  new_alerts_count: number
  overall_severity: string
  prediction_source: string
  ai_assessments: AiAssessmentsPayload | null
}

export type SimulationPredictionsResponse = UnconfirmedPayload
export type SimulationMetricsResponse = FireMetricsPayload & {
  simulation_id: string
  history: unknown[]
  model_metadata: Record<string, unknown>
}
