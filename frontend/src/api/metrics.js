import { CONFIRMED_ENDPOINTS, apiClient, assertSimulationId } from './client'

function buildRequestConfig(params, config) {
  const mergedParams = { ...config?.params, ...params }
  if (Object.keys(mergedParams).length === 0) {
    return config
  }
  return { ...config, params: mergedParams }
}

/**
 * Fetch aggregated wildfire and containment metrics for a simulation.
 * Endpoint: GET /api/simulations/{simulation_id}/metrics
 */
export async function getSimulationMetrics(simulationId, params = {}, config = {}) {
  assertSimulationId(simulationId)
  const response = await apiClient.get(
    CONFIRMED_ENDPOINTS.simulationMetrics(simulationId),
    buildRequestConfig(params, config)
  )
  return response.data
}

/**
 * Run a baseline vs. optimised evaluation on the backend.
 * Endpoint: POST /api/evaluations/run
 */
export async function runEvaluation(payload = {}, config = {}) {
  const response = await apiClient.post(CONFIRMED_ENDPOINTS.evaluationsRun, payload, config)
  return response.data
}

/**
 * List persisted evaluation runs from the backend.
 * Endpoint: GET /api/evaluations
 */
export async function listEvaluations(params = {}, config = {}) {
  const response = await apiClient.get(
    CONFIRMED_ENDPOINTS.evaluations,
    buildRequestConfig(params, config)
  )
  return response.data
}

/**
 * Fetch the read-only 3-model wildfire intensity temporal-holdout evaluation.
 * Endpoint: GET /api/models/intensity-evaluation
 */
export async function getIntensityModelEvaluation(config = {}) {
  const response = await apiClient.get('/api/models/intensity-evaluation', config)
  return response.data
}

/**
 * Run live FIRELINE v2.0.0 wildfire intensity prediction.
 * Endpoint: POST /api/models/predict-intensity
 */
export async function predictWildfireIntensity(payload, config = {}) {
  const response = await apiClient.post('/api/models/predict-intensity', payload, config)
  return response.data
}
