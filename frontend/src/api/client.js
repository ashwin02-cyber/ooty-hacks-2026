import axios from 'axios'

/**
 * Backend base URL configured via Vite env, with local development fallback.
 * All wildfire simulation and response-unit state is owned by the backend.
 */
export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export const REQUEST_TIMEOUT_MS = 10000

/**
 * Confirmed backend endpoints verified in backend/main.py.
 */
export const CONFIRMED_ENDPOINTS = Object.freeze({
  health: '/health',
  systemStatus: '/api/system/status',
  observations: '/api/observations',
  simulations: '/api/simulations',
  simulationById: (id) => `/api/simulations/${encodeURIComponent(id)}`,
  simulationStart: (id) => `/api/simulations/${encodeURIComponent(id)}/start`,
  simulationPause: (id) => `/api/simulations/${encodeURIComponent(id)}/pause`,
  simulationStep: (id) => `/api/simulations/${encodeURIComponent(id)}/step`,
  simulationReset: (id) => `/api/simulations/${encodeURIComponent(id)}/reset`,
  simulationGrid: (id) => `/api/simulations/${encodeURIComponent(id)}/grid`,
  simulationMetrics: (id) => `/api/simulations/${encodeURIComponent(id)}/metrics`,
  simulationImpact: (id) => `/api/simulations/${encodeURIComponent(id)}/impact`,
  simulationImpactAssess: (id) => `/api/simulations/${encodeURIComponent(id)}/impact/assess`,
  simulationAlerts: (id) => `/api/simulations/${encodeURIComponent(id)}/alerts`,
  simulationAlertsEvaluate: (id) => `/api/simulations/${encodeURIComponent(id)}/alerts/evaluate`,
  simulationAlertAcknowledge: (id, alertId) =>
    `/api/simulations/${encodeURIComponent(id)}/alerts/${encodeURIComponent(alertId)}/acknowledge`,
  simulationRecommendations: (id) => `/api/simulations/${encodeURIComponent(id)}/recommendations`,
  simulationRecommendationStatus: (id, recId) =>
    `/api/simulations/${encodeURIComponent(id)}/recommendations/${encodeURIComponent(recId)}/status`,
  simulationUnits: (id) => `/api/simulations/${encodeURIComponent(id)}/units`,
  simulationAllocate: (id) => `/api/simulations/${encodeURIComponent(id)}/allocate`,
  simulationStations: (id) => `/api/simulations/${encodeURIComponent(id)}/stations`,
  simulationDispatch: (id) => `/api/simulations/${encodeURIComponent(id)}/dispatch`,
  simulationDispatchApprove: (id, dispatchId) =>
    `/api/simulations/${encodeURIComponent(id)}/dispatch/${encodeURIComponent(dispatchId)}/approve`,
  evaluationsRun: '/api/evaluations/run',
  evaluations: '/api/evaluations',
})

/**
 * Agreed simulation grid constants (snake_case contract).
 * - 64 x 64 grid
 * - 100 metre cell resolution
 * - 10 minutes per simulation step
 * - Actual fire states: unburned, burning, burned, non_fuel, uninitialized
 */
export const CONFIRMED_FIRE_STATES = Object.freeze([
  'unburned',
  'burning',
  'burned',
  'non_fuel',
  'uninitialized',
])

export const SIMULATION_CONTRACT = Object.freeze({
  grid_size: 64,
  cell_resolution_meters: 100,
  step_duration_minutes: 10,
})

/**
 * PROVISIONAL ENDPOINT PATHS
 * These endpoints are proposed in the integration contract and are NOT yet
 * confirmed as implemented on the backend. Do not call from the existing UI
 * until backend endpoints are verified.
 */
export const PROVISIONAL_ENDPOINTS = Object.freeze({
  simulationPredictions: (id) => `/api/simulations/${encodeURIComponent(id)}/predictions`,
})

export class ApiError extends Error {
  constructor(message, { status = null, code = 'API_ERROR', endpoint = null, details = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.endpoint = endpoint
    this.details = details
  }
}

export function assertSimulationId(simulationId) {
  const isValidString = typeof simulationId === 'string' && simulationId.trim().length > 0
  const isValidNumber = typeof simulationId === 'number' && Number.isFinite(simulationId)

  if (!isValidString && !isValidNumber) {
    throw new ApiError('A valid simulation id is required', {
      code: 'INVALID_ARGUMENT',
    })
  }
}

function formatErrorValue(value) {
  if (typeof value === 'string') {
    return value.trim()
  }
  if (Array.isArray(value)) {
    return value
      .map((item) => formatErrorValue(item))
      .filter(Boolean)
      .join('; ')
  }
  if (typeof value === 'object' && value !== null) {
    if (typeof value.msg === 'string' && value.msg.trim()) {
      return value.msg.trim()
    }
    if (typeof value.message === 'string' && value.message.trim()) {
      return value.message.trim()
    }
    try {
      return JSON.stringify(value)
    } catch {
      return ''
    }
  }
  if (value !== undefined && value !== null) {
    return String(value)
  }
  return ''
}

function extractHttpErrorMessage(data, status) {
  if (typeof data === 'string' && data.trim()) {
    return data.trim()
  }
  if (typeof data === 'object' && data !== null) {
    const candidate = data.detail !== undefined ? data.detail : data.message
    const formatted = formatErrorValue(candidate)
    if (formatted) {
      return formatted
    }
  }
  return `Request failed with status ${status}`
}

export function normalizeApiError(error) {
  if (error instanceof ApiError) {
    return error
  }

  const endpoint = error?.config?.url || null

  if (error?.response) {
    const { status, data } = error.response
    const detailMessage = extractHttpErrorMessage(data, status)

    return new ApiError(detailMessage, {
      status,
      code: status === 404 ? 'ENDPOINT_NOT_FOUND' : 'HTTP_ERROR',
      endpoint,
      details: data ?? null,
    })
  }

  if (error?.code === 'ECONNABORTED' || error?.code === 'ETIMEDOUT') {
    return new ApiError(`Request timed out after ${REQUEST_TIMEOUT_MS}ms`, {
      code: 'TIMEOUT',
      endpoint,
    })
  }

  if (error?.request) {
    return new ApiError('Backend service unreachable', {
      code: 'NETWORK_ERROR',
      endpoint,
    })
  }

  return new ApiError(error?.message || 'Unexpected API client error', {
    code: 'CLIENT_ERROR',
    endpoint,
  })
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: REQUEST_TIMEOUT_MS,
  headers: {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  },
})

apiClient.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(normalizeApiError(error))
)

export function isPlainObject(value) {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

/**
 * Reusable transport helper returning `{ ok, data, error }` without throwing.
 * Ensures consistent timeout, AbortSignal, and ApiError normalization.
 */
export async function safeApiRequest({
  method = 'GET',
  url,
  data,
  params,
  timeout = REQUEST_TIMEOUT_MS,
  signal,
  headers,
} = {}) {
  try {
    const response = await apiClient.request({
      method,
      url,
      data,
      params,
      timeout,
      signal,
      headers,
    })
    return { ok: true, data: response.data, error: null }
  } catch (err) {
    return { ok: false, data: null, error: normalizeApiError(err) }
  }
}

export async function checkBackendHealth(timeoutMs = 1500, signal) {
  try {
    const response = await apiClient.get(CONFIRMED_ENDPOINTS.health, {
      timeout: timeoutMs,
      signal,
    })
    if (isPlainObject(response.data) && response.data.status === 'ok') {
      return { online: true, error: null }
    }
    return {
      online: false,
      error: new ApiError('Unexpected backend health payload', {
        code: 'INVALID_RESPONSE',
        endpoint: CONFIRMED_ENDPOINTS.health,
        details: response.data ?? null,
      }),
    }
  } catch (err) {
    return {
      online: false,
      error: normalizeApiError(err),
    }
  }
}
