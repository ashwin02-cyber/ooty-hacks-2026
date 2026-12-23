import { apiClient } from './client'

export async function getBlackoutStatus(config = {}) {
  const response = await apiClient.get('/api/blackout/status', config)
  return response.data
}

export async function getBlackoutDemo(step = 4, config = {}) {
  const safeStep = Number.isInteger(step) && step >= 0 ? step : 4
  const response = await apiClient.get('/api/blackout/demo', {
    ...config,
    params: { ...config?.params, step: safeStep },
  })
  return response.data
}

export async function reconstructBlackout(payload, config = {}) {
  const response = await apiClient.post('/api/blackout/reconstruct', payload, config)
  return response.data
}
