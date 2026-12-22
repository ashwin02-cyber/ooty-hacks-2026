import { CONFIRMED_ENDPOINTS, apiClient, assertSimulationId } from './client'

/**
 * List active in-memory simulations on the backend.
 * Endpoint: GET /api/simulations
 */
export async function listSimulations(config = {}) {
  const response = await apiClient.get(CONFIRMED_ENDPOINTS.simulations, config)
  return response.data
}

/**
 * Create a new wildfire simulation session on the backend.
 * Requires `simulation_id` (1-64 chars) in payload.
 * Endpoint: POST /api/simulations
 */
export async function createSimulation(payload, config = {}) {
  if (!payload || typeof payload.simulation_id !== 'string' || !payload.simulation_id.trim()) {
    throw new Error('simulation_id is required to create a simulation')
  }
  const response = await apiClient.post(CONFIRMED_ENDPOINTS.simulations, payload, config)
  return response.data
}

/**
 * Fetch current simulation metadata and status.
 * Endpoint: GET /api/simulations/{simulation_id}
 */
export async function getSimulation(simulationId, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(CONFIRMED_ENDPOINTS.simulationById(simulationId), config)
  return response.data
}

/**
 * Start or resume simulation execution.
 * Endpoint: POST /api/simulations/{simulation_id}/start
 */
export async function startSimulation(simulationId, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.post(
    CONFIRMED_ENDPOINTS.simulationStart(simulationId),
    undefined,
    config
  )
  return response.data
}

/**
 * Pause simulation execution.
 * Endpoint: POST /api/simulations/{simulation_id}/pause
 */
export async function pauseSimulation(simulationId, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.post(
    CONFIRMED_ENDPOINTS.simulationPause(simulationId),
    undefined,
    config
  )
  return response.data
}

/**
 * Advance simulation by one 10-minute step.
 * Endpoint: POST /api/simulations/{simulation_id}/step
 */
export async function stepSimulation(simulationId, payload = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.post(
    CONFIRMED_ENDPOINTS.simulationStep(simulationId),
    payload,
    config
  )
  return response.data
}

/**
 * Reset simulation back to initial state.
 * Endpoint: POST /api/simulations/{simulation_id}/reset
 */
export async function resetSimulation(simulationId, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.post(
    CONFIRMED_ENDPOINTS.simulationReset(simulationId),
    undefined,
    config
  )
  return response.data
}
