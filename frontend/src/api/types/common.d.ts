/**
 * FIRELINE — Shared API Contract Types
 *
 * CONFIRMED SHARED FACTS:
 * - Grid dimensions: 64 x 64 (4,096 cells total)
 * - Cell resolution: 100m x 100m
 * - Actual fire states: 'unburned' | 'burning' | 'burned' | 'non_fuel'
 * - Predicted spread is separate from actual fire state
 * - Containment is separate from actual fire state
 * - JSON fields use snake_case
 */

export type ConfirmedGridSize = 64
export type ConfirmedCellResolutionMeters = 100
export type ConfirmedFireState = 'unburned' | 'burning' | 'burned' | 'non_fuel'
export type SeverityLevel = 'CRITICAL' | 'HIGH' | 'MODERATE' | 'LOW'
export type DataSourceMode = 'demo' | 'backend_connected_demo' | 'live'

/**
 * Placeholder for unconfirmed request/response payloads.
 * AWAITING BACKEND CONTRACT VERIFICATION — do not invent fields.
 */
export type UnconfirmedPayload = unknown

export interface ApiErrorShape {
  name: string
  message: string
  status: number | null
  code: string
  endpoint: string | null
  details: unknown
}

export interface SafeApiResult<T = unknown> {
  ok: boolean
  data: T | null
  error: ApiErrorShape | null
}

export interface BackendHealthPayload {
  status: 'ok' | string
  service?: string
}

export interface BackendHealthResult {
  online: boolean
  error: ApiErrorShape | null
}
