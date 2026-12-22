/**
 * FIRELINE — Firefighter Safety Alerts, Units, Stations & Multi-Station Dispatch Contract Types
 *
 * Verified against backend/main.py, backend/services/alert_dispatch.py,
 * and backend/agents/firefighter.py.
 */

import type { SeverityLevel } from './common'

export interface BackendAlertItem {
  alert_id: string
  incident_id: string
  firefighter_id: string
  station_id: string | null
  severity: SeverityLevel
  dedup_key?: string
  message: string
  location: {
    row: number
    col: number
  }
  distance_to_fire: number
  distance_to_fire_meters: number | null
  local_spread_probability: number
  prediction_source: string
  risk_reason: string
  recommended_action: string
  created_at: string
  acknowledgement_status: 'unacknowledged' | 'acknowledged'
  acknowledged_by: string | null
  acknowledged_at: string | null
}

export interface BackendAlertsResponse {
  ok: boolean
  data: BackendAlertItem[]
  meta?: {
    count: number
    thresholds?: Record<string, number>
  }
}

export interface AcknowledgeAlertRequest {
  acknowledged_by?: string
}

export interface AcknowledgeAlertResponse {
  ok: boolean
  data: BackendAlertItem
}

export interface BackendUnitItem {
  unit_id: string
  callsign: string
  station_id: string | null
  row: number
  col: number
  status: 'available' | 'deployed' | 'refilling' | 'cooldown' | string
  capacity: number
  remaining_resource: number
  movement_range: number
  cooldown_remaining: number
  assignment: {
    target_row: number
    target_col: number
    priority?: number
    reason?: string
  } | null
  total_travel_distance: number
  total_resource_consumed: number
}

export interface BackendStationItem {
  station_id: string
  station_name: string
  location: {
    row: number
    col: number
  }
  total_personnel: number
  available_personnel: number
  deployed_personnel: number
  station_status: 'operational' | 'limited' | 'offline' | string
  is_demo: boolean
  created_at: string
}

export interface BackendDispatchSupportingStation {
  station_id: string
  station_name: string
  location: {
    row: number
    col: number
  }
  distance_cells: number
  distance_meters: number
  role: 'primary_nearest' | 'supporting_escalation' | string
  available_before: number
  personnel_requested: number
  personnel_committed?: number
  station_status: string
}

export interface BackendDispatchPlan {
  dispatch_id: string
  simulation_id: string
  incident_id: string
  incident_location: {
    row: number
    col: number
  }
  incident_severity: SeverityLevel
  nearest_station: string | null
  supporting_stations: BackendDispatchSupportingStation[]
  assigned_units: string[]
  personnel_required: number
  personnel_assigned: number
  personnel_requested: number
  remaining_shortage: number
  approval_status: 'pending_approval' | 'approved' | 'rejected'
  requires_human_approval: boolean
  approved_by: string | null
  approved_at: string | null
  notes: string
  created_at: string
}

export interface CreateDispatchRequest {
  incident_id: string
  incident_row: number
  incident_col: number
  personnel_required: number
  incident_severity?: SeverityLevel
  notes?: string
}

export interface ApproveDispatchRequest {
  approved_by?: string
  decision: 'approve' | 'reject'
}

export type SimulationAlertsResponse = BackendAlertsResponse
export type SimulationUnitsResponse = { ok: boolean; data: BackendUnitItem[]; meta?: { count: number } }
export type SimulationStationsResponse = { ok: boolean; data: BackendStationItem[]; meta?: { count: number } }
export type SimulationDispatchResponse = { ok: boolean; data: BackendDispatchPlan[]; meta?: { count: number } }
export type ApproveDispatchResponse = { ok: boolean; data: BackendDispatchPlan }
