import { CONFIRMED_ENDPOINTS, apiClient, assertSimulationId } from './client'

function buildRequestConfig(params, config) {
  const mergedParams = { ...config?.params, ...params }
  if (Object.keys(mergedParams).length === 0) {
    return config
  }
  return { ...config, params: mergedParams }
}

/**
 * Fetch backend-managed response-unit state for a simulation.
 * Endpoint: GET /api/simulations/{simulation_id}/units
 */
export async function getSimulationUnits(simulationId, params = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(
    CONFIRMED_ENDPOINTS.simulationUnits(simulationId),
    buildRequestConfig(params, config)
  )
  return response.data
}

/**
 * Run backend resource allocation strategy for active frontier targets.
 * Endpoint: POST /api/simulations/{simulation_id}/allocate
 */
export async function allocateSimulationResources(
  simulationId,
  payload = { strategy: 'optimised' },
  config = {}
) {
  assertSimulationId(simulationId)
  const response = await apiClient.post(
    CONFIRMED_ENDPOINTS.simulationAllocate(simulationId),
    payload,
    config
  )
  return response.data
}
