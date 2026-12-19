import { PROVISIONAL_ENDPOINTS, apiClient, assertSimulationId } from './client'

function buildRequestConfig(params, config) {
  const mergedParams = { ...config?.params, ...params }
  if (Object.keys(mergedParams).length === 0) {
    return config
  }
  return { ...config, params: mergedParams }
}

/**
 * PROVISIONAL: Fetch actual 64x64 (100m resolution) fire grid state.
 * Actual fire state is kept separate from predicted spread per contract.
 * Endpoint: GET /api/simulations/{id}/grid
 */
export async function getSimulationGrid(simulationId, params = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(
    PROVISIONAL_ENDPOINTS.simulationGrid(simulationId),
    buildRequestConfig(params, config)
  )
  return response.data
}

/**
 * PROVISIONAL: Fetch predicted spread output for a simulation.
 * Predicted spread is retrieved separately from actual fire state.
 * Endpoint: GET /api/simulations/{id}/predictions
 */
export async function getSimulationPredictions(simulationId, params = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(
    PROVISIONAL_ENDPOINTS.simulationPredictions(simulationId),
    buildRequestConfig(params, config)
  )
  return response.data
}
