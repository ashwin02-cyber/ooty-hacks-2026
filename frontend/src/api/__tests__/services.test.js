import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiClient } from '../client'
import {
  createSimulation,
  getSimulation,
  pauseSimulation,
  resetSimulation,
  startSimulation,
  stepSimulation,
} from '../simulations'
import { getSimulationGrid, getSimulationPredictions } from '../grid'
import { getSimulationMetrics } from '../metrics'
import { getSimulationUnits } from '../units'

describe('api/services', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  describe('simulations.js', () => {
    it('creates and fetches simulations using confirmed routes', async () => {
      const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({ data: { simulation_id: 'sim-1' } })
      const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { simulation_id: 'sim-1', status: 'paused' } })

      const created = await createSimulation({ simulation_id: 'sim-1', scenario_name: 'demo' })
      expect(postSpy).toHaveBeenCalledWith(
        '/api/simulations',
        { simulation_id: 'sim-1', scenario_name: 'demo' },
        {}
      )
      expect(created).toEqual({ simulation_id: 'sim-1' })

      const fetched = await getSimulation('sim/1')
      expect(getSpy).toHaveBeenCalledWith('/api/simulations/sim%2F1', {})
      expect(fetched).toEqual({ simulation_id: 'sim-1', status: 'paused' })
    })

    it('sends expected POST bodies for start, pause, step, and reset', async () => {
      const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({ data: { ok: true } })

      await startSimulation('sim-1')
      expect(postSpy).toHaveBeenNthCalledWith(1, '/api/simulations/sim-1/start', undefined, {})

      await pauseSimulation('sim-1')
      expect(postSpy).toHaveBeenNthCalledWith(2, '/api/simulations/sim-1/pause', undefined, {})

      await stepSimulation('sim-1')
      expect(postSpy).toHaveBeenNthCalledWith(3, '/api/simulations/sim-1/step', {}, {})

      await resetSimulation('sim-1')
      expect(postSpy).toHaveBeenNthCalledWith(4, '/api/simulations/sim-1/reset', undefined, {})
    })

    it('rejects invalid simulation IDs before making requests', async () => {
      const getSpy = vi.spyOn(apiClient, 'get')
      const postSpy = vi.spyOn(apiClient, 'post')

      await expect(getSimulation('')).rejects.toBeInstanceOf(ApiError)
      await expect(startSimulation('   ')).rejects.toBeInstanceOf(ApiError)
      await expect(pauseSimulation(null)).rejects.toBeInstanceOf(ApiError)
      await expect(stepSimulation(NaN)).rejects.toBeInstanceOf(ApiError)
      await expect(resetSimulation({})).rejects.toBeInstanceOf(ApiError)

      expect(getSpy).not.toHaveBeenCalled()
      expect(postSpy).not.toHaveBeenCalled()
    })
  })

  describe('grid.js, metrics.js, and units.js parameter merging', () => {
    it('merges config.params and explicit params with explicit taking precedence', async () => {
      const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { ok: true } })

      await getSimulationGrid(
        'sim-1',
        { timestep: 5 },
        { timeout: 3000, params: { timestep: 1, format: 'dense' } }
      )
      expect(getSpy).toHaveBeenNthCalledWith(1, '/api/simulations/sim-1/grid', {
        timeout: 3000,
        params: { timestep: 5, format: 'dense' },
      })

      await getSimulationPredictions(
        'sim-1',
        { horizon: 2 },
        { params: { horizon: 1, model: 'baseline' } }
      )
      expect(getSpy).toHaveBeenNthCalledWith(2, '/api/simulations/sim-1/predictions', {
        params: { horizon: 2, model: 'baseline' },
      })

      await getSimulationMetrics(
        'sim-1',
        { sector: 'SEC-01' },
        { params: { sector: 'ALL', include_history: true } }
      )
      expect(getSpy).toHaveBeenNthCalledWith(3, '/api/simulations/sim-1/metrics', {
        params: { sector: 'SEC-01', include_history: true },
      })

      await getSimulationUnits(
        'sim-1',
        { status: 'DEPLOYED' },
        { params: { status: 'STAGING', sector: 'SEC-01' } }
      )
      expect(getSpy).toHaveBeenNthCalledWith(4, '/api/simulations/sim-1/units', {
        params: { status: 'DEPLOYED', sector: 'SEC-01' },
      })
    })

    it('does not attach an empty params object when no params are provided', async () => {
      const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue({ data: {} })

      await getSimulationGrid('sim-2', undefined, { timeout: 2000 })
      expect(getSpy).toHaveBeenNthCalledWith(1, '/api/simulations/sim-2/grid', { timeout: 2000 })

      await getSimulationMetrics('sim-2')
      expect(getSpy).toHaveBeenNthCalledWith(2, '/api/simulations/sim-2/metrics', {})

      await getSimulationUnits('sim-2')
      expect(getSpy).toHaveBeenNthCalledWith(3, '/api/simulations/sim-2/units', {})
    })
  })
})
