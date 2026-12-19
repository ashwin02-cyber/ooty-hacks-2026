import { PROVISIONAL_ENDPOINTS, apiClient, assertSimulationId } from './client'

function buildRequestConfig(params, config) {
  const mergedParams = { ...config?.params, ...params }
  if (Object.keys(mergedParams).length === 0) {
    return config
  }
  return { ...config, params: mergedParams }
}

/**
 * PROVISIONAL: Fetch aggregated wildfire and containment metrics for a simulation.
 * Endpoint: GET /api/simulations/{id}/metrics
 */
export async function getSimulationMetrics(simulationId, params = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(
    PROVISIONAL_ENDPOINTS.simulationMetrics(simulationId),
    buildRequestConfig(params, config)
  )
  return response.data
}
