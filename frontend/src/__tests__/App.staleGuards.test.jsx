import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import * as client from '../api/client'
import * as simulations from '../api/simulations'
import * as grid from '../api/grid'
import * as impact from '../api/impact'
import * as dispatch from '../api/dispatch'
import * as units from '../api/units'
import * as metrics from '../api/metrics'

vi.mock('../components/WildfireMapCanvas', () => ({
  default: () => <div data-testid="wildfire-map-mock" />,
}))

vi.mock('../components/SchematicGridCanvas', () => ({
  default: () => <div data-testid="schematic-grid-mock" />,
}))

function createDeferred() {
  let resolve
  let reject
  const promise = new Promise((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

function make4096Cells() {
  const cells = []
  for (let r = 0; r < 64; r++) {
    for (let c = 0; c < 64; c++) {
      cells.push({
        row: r,
        col: c,
        fire_state: 'unburned',
        risk_level: 'low',
        predicted_spread_probability: 0,
      })
    }
  }
  return cells
}

describe('App initial cell_size_meters propagation and stale async guards', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(client, 'checkBackendHealth').mockResolvedValue({
      online: true,
      data: { status: 'ok' },
      error: null,
    })
    vi.spyOn(metrics, 'listEvaluations').mockResolvedValue({ ok: true, data: [] })
    vi.spyOn(dispatch, 'getSimulationStations').mockResolvedValue({ ok: true, data: [] })
    vi.spyOn(dispatch, 'getSimulationDispatch').mockResolvedValue({ ok: true, data: [] })
    vi.spyOn(units, 'getSimulationUnits').mockResolvedValue({ ok: true, data: [] })
    vi.spyOn(impact, 'getSimulationRecommendations').mockResolvedValue({ ok: true, data: [] })
    vi.spyOn(metrics, 'getSimulationMetrics').mockResolvedValue({
      simulation_id: 'SIM-META-50',
      current_step: 0,
      elapsed_minutes: 0,
      total_burning_cells: 4,
      total_burned_cells: 2,
      total_burned_area_hectares: 0.5,
      suppressed_cells: 0,
      history: [],
    })
  })

  it('uses gridResponse.metadata.cell_size_meters for initial Live Mode area calculation', async () => {
    const user = userEvent.setup()

    vi.spyOn(simulations, 'createSimulation').mockResolvedValue({
      simulation_id: 'SIM-META-50',
      scenario_name: 'meta_50m_test',
      current_step: 0,
      elapsed_minutes: 0,
      is_running: false,
      is_completed: false,
      status: 'paused',
      fire_metrics: {
        total_burning_cells: 4,
        total_burned_cells: 2,
        total_burned_area_hectares: 0.5,
        suppressed_cells: 0,
      },
    })
    vi.spyOn(grid, 'getSimulationGrid').mockResolvedValue({
      simulation_id: 'SIM-META-50',
      current_step: 0,
      elapsed_minutes: 0,
      prediction_source: 'simulation_engine_estimate',
      data_source: 'synthetic_demo',
      is_demo: true,
      metadata: { cell_size_meters: 50 },
      cells: make4096Cells(),
    })
    vi.spyOn(impact, 'getSimulationImpact').mockResolvedValue({
      ok: true,
      data: {
        assessment_id: 'IMP-1',
        simulation_id: 'SIM-META-50',
        step: 0,
        overall_severity: 'MODERATE',
        summary: {},
        currently_affected_regions: [],
        predicted_affected_regions: [],
        potentially_vulnerable_regions: [],
        all_regions: [],
      },
    })
    vi.spyOn(dispatch, 'getSimulationAlerts').mockResolvedValue({ ok: true, data: [] })

    render(<App />)

    const connectBtn = await screen.findByRole('button', { name: 'Connect Live Sim' })
    await user.click(connectBtn)

    await waitFor(() => {
      expect(screen.getByText('1.5 ha affected')).toBeInTheDocument()
    })
    expect(screen.getByText('4 cells · 1 ha')).toBeInTheDocument()
    expect(screen.getByText('2 cells · 0.5 ha')).toBeInTheDocument()
  })

  it('ignores stale operational & impact responses after switching to Demo Mode', async () => {
    const user = userEvent.setup()
    const deferredAlerts = createDeferred()
    const deferredImpact = createDeferred()

    vi.spyOn(simulations, 'createSimulation').mockResolvedValue({
      simulation_id: 'SIM-STALE-1',
      scenario_name: 'stale_guard_test',
      current_step: 0,
      elapsed_minutes: 0,
      is_running: false,
      is_completed: false,
      status: 'paused',
      fire_metrics: {
        total_burning_cells: 1,
        total_burned_cells: 0,
        total_burned_area_hectares: 0,
        suppressed_cells: 0,
      },
    })
    vi.spyOn(grid, 'getSimulationGrid').mockResolvedValue({
      simulation_id: 'SIM-STALE-1',
      current_step: 0,
      elapsed_minutes: 0,
      metadata: { cell_size_meters: 100 },
      cells: make4096Cells(),
    })
    vi.spyOn(impact, 'getSimulationImpact').mockResolvedValue({
      ok: true,
      data: {
        assessment_id: 'IMP-1',
        simulation_id: 'SIM-STALE-1',
        step: 0,
        overall_severity: 'MODERATE',
        summary: {},
        currently_affected_regions: [],
        predicted_affected_regions: [],
        potentially_vulnerable_regions: [],
        all_regions: [],
      },
    })
    const alertsSpy = vi
      .spyOn(dispatch, 'getSimulationAlerts')
      .mockReturnValue(deferredAlerts.promise)
    vi.spyOn(impact, 'assessSimulationImpact').mockReturnValue(deferredImpact.promise)

    render(<App />)

    const connectBtn = await screen.findByRole('button', { name: 'Connect Live Sim' })
    await user.click(connectBtn)

    await waitFor(() => {
      expect(alertsSpy).toHaveBeenCalledWith('SIM-STALE-1')
    })

    const demoBtn = await screen.findByRole('button', { name: 'Use Demo Mode' })
    await user.click(demoBtn)

    // Reject stale in-flight requests after returning to Demo Mode
    deferredAlerts.reject(new Error('STALE_ALERTS_ERROR'))
    deferredImpact.promise.catch(() => {})
    deferredImpact.reject(new Error('STALE_IMPACT_ERROR'))

    await waitFor(() => {
      expect(screen.getByText('Mudumalai-Region Forest Demonstration Scenario')).toBeInTheDocument()
    })
    expect(screen.queryByText('STALE_IMPACT_ERROR')).not.toBeInTheDocument()
    expect(screen.queryByText('STALE_ALERTS_ERROR')).not.toBeInTheDocument()
  })
})
