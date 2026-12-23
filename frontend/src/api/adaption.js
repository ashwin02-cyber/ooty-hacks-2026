import { apiClient } from './client'

export async function getAdaptionStatus(config = {}) {
  const response = await apiClient.get('/api/adaption/status', config)
  return response.data
}
