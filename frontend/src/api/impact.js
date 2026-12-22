import { CONFIRMED_ENDPOINTS, apiClient, assertSimulationId } from './client'

function buildRequestConfig(params, config) {
  const mergedParams = { ...config?.params, ...params }
  if (Object.keys(mergedParams).length === 0) {
    return config
  }
  return { ...config, params: mergedParams }
}

/**
 * Fetch authoritative backend regional impact assessment.
 * Endpoint: GET /api/simulations/{simulation_id}/impact
 */
export async function getSimulationImpact(simulationId, params = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(
    CONFIRMED_ENDPOINTS.simulationImpact(simulationId),
    buildRequestConfig(params, config)
  )
  return response.data
}

/**
 * Trigger synchronous regional impact assessment on the backend.
 * Endpoint: POST /api/simulations/{simulation_id}/impact/assess
 */
export async function assessSimulationImpact(simulationId, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.post(
    CONFIRMED_ENDPOINTS.simulationImpactAssess(simulationId),
    undefined,
    config
  )
  return response.data
}

/**
 * Fetch backend-generated emergency action recommendations and history.
 * Endpoint: GET /api/simulations/{simulation_id}/recommendations
 */
export async function getSimulationRecommendations(simulationId, params = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(
    CONFIRMED_ENDPOINTS.simulationRecommendations(simulationId),
    buildRequestConfig(params, config)
  )
  return response.data
}

/**
 * Update operator decision status for a recommendation.
 * Endpoint: POST /api/simulations/{simulation_id}/recommendations/{action_id}/status
 */
export async function updateRecommendationStatus(simulationId, recId, payload = {}, config = {}) {
  assertSimulationId(simulationId)
  if (!recId || typeof recId !== 'string') {
    throw new Error('A valid recommendation_id is required')
  }
  const response = await apiClient.post(
    CONFIRMED_ENDPOINTS.simulationRecommendationStatus(simulationId, recId),
    payload,
    config
  )
  return response.data
}
