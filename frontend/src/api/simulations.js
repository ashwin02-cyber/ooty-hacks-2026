import { PROVISIONAL_ENDPOINTS, apiClient, assertSimulationId } from './client'

/**
 * PROVISIONAL: Create a new wildfire simulation session on the backend.
 * Endpoint: POST /api/simulations
 */
export async function createSimulation(payload = {}, config = {}) {
  const response = await apiClient.post(PROVISIONAL_ENDPOINTS.simulations, payload, config)
  return response.data
}

/**
 * PROVISIONAL: Fetch current simulation metadata and status.
 * Endpoint: GET /api/simulations/{id}
 */
export async function getSimulation(simulationId, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(PROVISIONAL_ENDPOINTS.simulationById(simulationId), config)
  return response.data
}

/**
 * PROVISIONAL: Start or resume simulation execution.
 * Endpoint: POST /api/simulations/{id}/start
 */
export async function startSimulation(simulationId, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.post(
    PROVISIONAL_ENDPOINTS.simulationStart(simulationId),
    undefined,
    config
  )
  return response.data
}

/**
 * PROVISIONAL: Pause simulation execution.
 * Endpoint: POST /api/simulations/{id}/pause
 */
export async function pauseSimulation(simulationId, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.post(
    PROVISIONAL_ENDPOINTS.simulationPause(simulationId),
    undefined,
    config
  )
  return response.data
}

/**
 * PROVISIONAL: Advance simulation by one 10-minute step.
 * Endpoint: POST /api/simulations/{id}/step
 */
export async function stepSimulation(simulationId, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.post(
    PROVISIONAL_ENDPOINTS.simulationStep(simulationId),
    undefined,
    config
  )
  return response.data
}

/**
 * PROVISIONAL: Reset simulation back to initial state.
 * Endpoint: POST /api/simulations/{id}/reset
 */
export async function resetSimulation(simulationId, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.post(
    PROVISIONAL_ENDPOINTS.simulationReset(simulationId),
    undefined,
    config
  )
  return response.data
}
