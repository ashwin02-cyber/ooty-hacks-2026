import { PROVISIONAL_ENDPOINTS, apiClient, assertSimulationId } from './client'

function buildRequestConfig(params, config) {
  const mergedParams = { ...config?.params, ...params }
  if (Object.keys(mergedParams).length === 0) {
    return config
  }
  return { ...config, params: mergedParams }
}

/**
 * PROVISIONAL: Fetch backend-managed response-unit state for a simulation.
 * Endpoint: GET /api/simulations/{id}/units
 */
export async function getSimulationUnits(simulationId, params = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(
    PROVISIONAL_ENDPOINTS.simulationUnits(simulationId),
    buildRequestConfig(params, config)
  )
  return response.data
}
