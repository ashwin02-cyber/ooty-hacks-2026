import { CONFIRMED_ENDPOINTS, apiClient, assertSimulationId } from './client'

function buildRequestConfig(params, config) {
  const mergedParams = { ...config?.params, ...params }
  if (Object.keys(mergedParams).length === 0) {
    return config
  }
  return { ...config, params: mergedParams }
}

/**
 * Fetch firefighter safety alerts for a simulation.
 * Endpoint: GET /api/simulations/{simulation_id}/alerts
 */
export async function getSimulationAlerts(simulationId, params = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(
    CONFIRMED_ENDPOINTS.simulationAlerts(simulationId),
    buildRequestConfig(params, config)
  )
  return response.data
}

/**
 * Evaluate firefighter safety alerts for the current simulation step.
 * Sends no request body per backend contract.
 * Endpoint: POST /api/simulations/{simulation_id}/alerts/evaluate
 */
export async function evaluateSimulationAlerts(simulationId, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.post(
    CONFIRMED_ENDPOINTS.simulationAlertsEvaluate(simulationId),
    undefined,
    config
  )
  return response.data
}

/**
 * Acknowledge a firefighter alert on the backend.
 * Endpoint: POST /api/simulations/{simulation_id}/alerts/{alert_id}/acknowledge
 */
export async function acknowledgeAlert(simulationId, alertId, payload = {}, config = {}) {
  assertSimulationId(simulationId)
  if (!alertId || typeof alertId !== 'string') {
    throw new Error('A valid alert_id is required')
  }
  const response = await apiClient.post(
    CONFIRMED_ENDPOINTS.simulationAlertAcknowledge(simulationId, alertId),
    payload,
    config
  )
  return response.data
}

/**
 * Fetch fire stations registered for a simulation.
 * Endpoint: GET /api/simulations/{simulation_id}/stations
 */
export async function getSimulationStations(simulationId, params = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(
    CONFIRMED_ENDPOINTS.simulationStations(simulationId),
    buildRequestConfig(params, config)
  )
  return response.data
}

/**
 * Fetch multi-station dispatch plans for a simulation.
 * Endpoint: GET /api/simulations/{simulation_id}/dispatch
 */
export async function getSimulationDispatch(simulationId, params = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(
    CONFIRMED_ENDPOINTS.simulationDispatch(simulationId),
    buildRequestConfig(params, config)
  )
  return response.data
}

/**
 * Create a new multi-station dispatch plan (starts in pending_approval).
 * Endpoint: POST /api/simulations/{simulation_id}/dispatch
 */
export async function createSimulationDispatch(simulationId, payload, config = {}) {
  assertSimulationId(simulationId)
  if (!payload || typeof payload !== 'object') {
    throw new Error('A valid dispatch payload is required')
  }
  const response = await apiClient.post(
    CONFIRMED_ENDPOINTS.simulationDispatch(simulationId),
    payload,
    config
  )
  return response.data
}

/**
 * Approve or reject a pending multi-station dispatch plan.
 * Endpoint: POST /api/simulations/{simulation_id}/dispatch/{dispatch_id}/approve
 */
export async function approveSimulationDispatch(
  simulationId,
  dispatchId,
  payload = { approved_by: 'authorized_operator', decision: 'approve' },
  config = {}
) {
  assertSimulationId(simulationId)
  if (!dispatchId || typeof dispatchId !== 'string') {
    throw new Error('A valid dispatch_id is required')
  }
  const response = await apiClient.post(
    CONFIRMED_ENDPOINTS.simulationDispatchApprove(simulationId, dispatchId),
    payload,
    config
  )
  return response.data
}
