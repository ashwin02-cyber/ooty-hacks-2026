import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  API_BASE_URL,
  ApiError,
  CONFIRMED_ENDPOINTS,
  CONFIRMED_FIRE_STATES,
  PROVISIONAL_ENDPOINTS,
  REQUEST_TIMEOUT_MS,
  SIMULATION_CONTRACT,
  apiClient,
  assertSimulationId,
  checkBackendHealth,
  isPlainObject,
  normalizeApiError,
  safeApiRequest,
} from '../client'

describe('api/client', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('exposes agreed contract constants and provisional endpoints', () => {
    expect(API_BASE_URL).toBe('http://localhost:8000')
    expect(REQUEST_TIMEOUT_MS).toBe(10000)
    expect(SIMULATION_CONTRACT).toEqual({
      grid_size: 64,
      cell_resolution_meters: 100,
      step_duration_minutes: 10,
    })
    expect(CONFIRMED_ENDPOINTS.simulationById('sim/1')).toBe('/api/simulations/sim%2F1')
    expect(PROVISIONAL_ENDPOINTS.simulationPredictions('sim/1')).toBe('/api/simulations/sim%2F1/predictions')
  })

  describe('assertSimulationId', () => {
    it('accepts non-empty strings and finite numbers', () => {
      expect(() => assertSimulationId('sim-01')).not.toThrow()
      expect(() => assertSimulationId(0)).not.toThrow()
      expect(() => assertSimulationId(42)).not.toThrow()
    })

    it('rejects invalid simulation IDs with ApiError INVALID_ARGUMENT', () => {
      const invalidIds = ['', '   ', null, undefined, {}, [], NaN, Infinity, -Infinity, true]
      for (const badId of invalidIds) {
        expect(() => assertSimulationId(badId)).toThrowError(ApiError)
        try {
          assertSimulationId(badId)
        } catch (err) {
          expect(err.code).toBe('INVALID_ARGUMENT')
        }
      }
    })
  })

  describe('normalizeApiError', () => {
    it('returns an existing ApiError unchanged', () => {
      const existing = new ApiError('Existing', { code: 'CUSTOM' })
      expect(normalizeApiError(existing)).toBe(existing)
    })

    it('normalizes HTTP 404 as ENDPOINT_NOT_FOUND', () => {
      const normalized = normalizeApiError({
        config: { url: '/api/simulations/1' },
        response: { status: 404, data: { detail: 'Route missing' } },
      })
      expect(normalized).toBeInstanceOf(ApiError)
      expect(normalized.code).toBe('ENDPOINT_NOT_FOUND')
      expect(normalized.status).toBe(404)
      expect(normalized.message).toBe('Route missing')
      expect(normalized.endpoint).toBe('/api/simulations/1')
    })

    it('safely formats array and object detail/message payloads', () => {
      const arrayDetail = normalizeApiError({
        config: { url: '/api/simulations' },
        response: {
          status: 422,
          data: {
            detail: [{ msg: 'Field required' }, { message: 'Must be positive' }],
          },
        },
      })
      expect(arrayDetail.message).toBe('Field required; Must be positive')
      expect(arrayDetail.code).toBe('HTTP_ERROR')

      const objectMessage = normalizeApiError({
        response: {
          status: 400,
          data: { message: { reason: 'bad_input' } },
        },
      })
      expect(objectMessage.message).toBe('{"reason":"bad_input"}')
    })

    it('normalizes ECONNABORTED and ETIMEDOUT as TIMEOUT', () => {
      const aborted = normalizeApiError({
        code: 'ECONNABORTED',
        config: { url: '/health' },
      })
      expect(aborted.code).toBe('TIMEOUT')
      expect(aborted.message).toContain(String(REQUEST_TIMEOUT_MS))

      const timedOut = normalizeApiError({
        code: 'ETIMEDOUT',
        config: { url: '/health' },
      })
      expect(timedOut.code).toBe('TIMEOUT')
    })

    it('normalizes network and client errors', () => {
      const netErr = normalizeApiError({ request: {}, config: { url: '/health' } })
      expect(netErr.code).toBe('NETWORK_ERROR')
      expect(netErr.message).toBe('Backend service unreachable')

      const clientErr = normalizeApiError(new Error('Unexpected failure'))
      expect(clientErr.code).toBe('CLIENT_ERROR')
      expect(clientErr.message).toBe('Unexpected failure')
    })
  })

  describe('apiClient interceptor', () => {
    it('normalizes adapter rejections into ApiError', async () => {
      await expect(
        apiClient.get('/health', {
          adapter: () =>
            Promise.reject({
              code: 'ETIMEDOUT',
              config: { url: '/health' },
            }),
        })
      ).rejects.toMatchObject({
        name: 'ApiError',
        code: 'TIMEOUT',
        endpoint: '/health',
      })
    })
  })

  describe('checkBackendHealth', () => {
    it('returns online: true when /health returns status ok', async () => {
      const spy = vi.spyOn(apiClient, 'get').mockResolvedValue({
        data: { status: 'ok', service: 'backend' },
      })

      const res = await checkBackendHealth(1500)
      expect(spy).toHaveBeenCalledWith('/health', { timeout: 1500, signal: undefined })
      expect(res).toEqual({ online: true, error: null })
    })

    it('returns online: false with INVALID_RESPONSE for unexpected payloads', async () => {
      vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { status: 'degraded' } })

      const res = await checkBackendHealth(1500)
      expect(res.online).toBe(false)
      expect(res.error).toBeInstanceOf(ApiError)
      expect(res.error.code).toBe('INVALID_RESPONSE')
    })

    it('returns online: false with normalized ApiError when request fails', async () => {
      vi.spyOn(apiClient, 'get').mockRejectedValue(
        new ApiError('Backend service unreachable', { code: 'NETWORK_ERROR', endpoint: '/health' })
      )

      const res = await checkBackendHealth(1500)
      expect(res.online).toBe(false)
      expect(res.error.code).toBe('NETWORK_ERROR')
    })
  })

  describe('isPlainObject', () => {
    it('distinguishes plain objects from arrays and primitives', () => {
      expect(isPlainObject({ ok: true })).toBe(true)
      expect(isPlainObject([])).toBe(false)
      expect(isPlainObject(null)).toBe(false)
      expect(isPlainObject('str')).toBe(false)
    })
  })

  describe('CONFIRMED_ENDPOINTS and safeApiRequest', () => {
    it('exposes confirmed endpoints separately from provisional endpoints', () => {
      expect(CONFIRMED_ENDPOINTS.health).toBe('/health')
      expect(CONFIRMED_ENDPOINTS.observations).toBe('/api/observations')
      expect(CONFIRMED_ENDPOINTS.simulations).toBe('/api/simulations')
      expect(CONFIRMED_FIRE_STATES).toEqual([
        'unburned',
        'burning',
        'burned',
        'non_fuel',
        'uninitialized',
      ])
    })

    it('returns { ok: true, data, error: null } on success', async () => {
      const spy = vi.spyOn(apiClient, 'request').mockResolvedValue({
        data: { status: 'ok' },
      })

      const res = await safeApiRequest({ method: 'GET', url: '/health' })
      expect(spy).toHaveBeenCalled()
      expect(res).toEqual({ ok: true, data: { status: 'ok' }, error: null })
    })

    it('returns { ok: false, data: null, error } with normalized ApiError on failure', async () => {
      vi.spyOn(apiClient, 'request').mockRejectedValue(
        new ApiError('Not found', { status: 404, code: 'ENDPOINT_NOT_FOUND', endpoint: '/missing' })
      )

      const res = await safeApiRequest({ method: 'GET', url: '/missing' })
      expect(res.ok).toBe(false)
      expect(res.data).toBeNull()
      expect(res.error).toBeInstanceOf(ApiError)
      expect(res.error.code).toBe('ENDPOINT_NOT_FOUND')
    })
  })
})
