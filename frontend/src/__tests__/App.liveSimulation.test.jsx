import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { ApiError, checkBackendHealth } from '../api/client'
import * as simApi from '../api/simulations'
import * as gridApi from '../api/grid'
import * as impactApi from '../api/impact'
import * as dispatchApi from '../api/dispatch'
import * as unitsApi from '../api/units'
import * as metricsApi from '../api/metrics'

vi.mock('../components/WildfireMapCanvas', () => ({
  default: () => <div data-testid="wildfire-map-mock" />,
}))

vi.mock('../components/SchematicGridCanvas', () => ({
  default: () => <div data-testid="schematic-grid-canvas" />,
}))

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    checkBackendHealth: vi.fn(),
  }
})

function makeGridResponse(simId = 'SIM-TEST', step = 0) {
  const cells = []
  for (let r = 0; r < 64; r++) {
    for (let c = 0; c < 64; c++) {
      cells.push({
        row: r,
        col: c,
        fire_state: r === 30 && c === 24 ? 'burning' : 'unburned',
        predicted_spread_probability: 0.0,
        risk_level: 'none',
        elevation_m: 1800,
        slope_degrees: 10,
        vegetation_density: 0.78,
        moisture: 0.24,
        wind_speed: 9.5,
        wind_direction_degrees: 80,
      })
    }
  }
  return {
    simulation_id: simId,
    current_step: step,
    elapsed_minutes: step * 10,
    prediction_source: 'simulation_engine_estimate',
    data_source: 'synthetic_demo',
    is_demo: true,
    metadata: { rows: 64, cols: 64, cell_size_meters: 100, crs: null, origin: null },
    cells,
  }
}

describe('App live simulation lifecycle & grid integration', () => {
  beforeEach(() => {
    checkBackendHealth.mockResolvedValue({ online: true, error: null })
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.clearAllMocks()
  })

  it('creates a live simulation, renders schematic grid, steps once, and resets', async () => {
    const user = userEvent.setup()

    vi.spyOn(simApi, 'createSimulation').mockResolvedValue({
      simulation_id: 'SIM-TEST',
      status: 'created',
      is_running: false,
      is_completed: false,
      current_step: 0,
      elapsed_minutes: 0,
      scenario_name: 'demo_nilgiris_ridge',
      data_source: 'synthetic_demo',
      is_demo: true,
      fire_metrics: {
        total_burning_cells: 1,
        total_burned_cells: 0,
        total_burned_area_hectares: 0,
        suppressed_cells: 0,
      },
    })
    vi.spyOn(gridApi, 'getSimulationGrid').mockResolvedValue(makeGridResponse('SIM-TEST', 0))
    vi.spyOn(impactApi, 'getSimulationImpact').mockResolvedValue({
      ok: true,
      data: {
        assessment_id: 'IMP-INIT',
        step: 0,
        elapsed_minutes: 0,
        overall_severity: 'MODERATE',
        prediction_source: 'simulation_engine_estimate',
        summary: {
          total_burning_cells: 1,
          total_burned_cells: 0,
          total_burned_area_hectares: 0,
          currently_affected_count: 0,
          predicted_affected_count: 0,
          potentially_vulnerable_count: 0,
        },
        currently_affected_regions: [],
        predicted_affected_regions: [],
        potentially_vulnerable_regions: [],
      },
    })
    const reassessSpy = vi.spyOn(impactApi, 'assessSimulationImpact').mockResolvedValue({
      ok: true,
      data: {
        assessment_id: 'IMP-REASSESS',
        step: 1,
        elapsed_minutes: 10,
        overall_severity: 'HIGH',
        prediction_source: 'simulation_engine_estimate',
        summary: {
          total_burning_cells: 2,
          total_burned_cells: 1,
          total_burned_area_hectares: 1.0,
          currently_affected_count: 0,
          predicted_affected_count: 0,
          potentially_vulnerable_count: 0,
        },
        currently_affected_regions: [],
        predicted_affected_regions: [],
        potentially_vulnerable_regions: [],
      },
    })
    vi.spyOn(dispatchApi, 'getSimulationAlerts').mockResolvedValue({
      ok: true,
      data: [
        {
          alert_id: 'ALT-LIVE-1',
          incident_id: 'INC-SIM-TEST',
          firefighter_id: 'FF-01',
          station_id: 'STN-NORTH',
          severity: 'HIGH',
          location: { row: 22, col: 20 },
          distance_to_fire_meters: 250,
          risk_reason: 'Active fire within 3 cells',
          recommended_action: 'Prepare withdrawal',
          created_at: '2026-12-22T06:00:00Z',
          acknowledgement_status: 'unacknowledged',
          acknowledged_by: null,
          acknowledged_at: null,
        },
      ],
    })
    const ackAlertSpy = vi.spyOn(dispatchApi, 'acknowledgeAlert').mockResolvedValue({
      ok: true,
      data: {
        alert_id: 'ALT-LIVE-1',
        incident_id: 'INC-SIM-TEST',
        firefighter_id: 'FF-01',
        station_id: 'STN-NORTH',
        severity: 'HIGH',
        location: { row: 22, col: 20 },
        distance_to_fire_meters: 250,
        risk_reason: 'Active fire within 3 cells',
        recommended_action: 'Prepare withdrawal',
        created_at: '2026-12-22T06:00:00Z',
        acknowledgement_status: 'acknowledged',
        acknowledged_by: 'incident_commander',
        acknowledged_at: '2026-12-22T06:01:00Z',
      },
    })
    vi.spyOn(dispatchApi, 'getSimulationStations').mockResolvedValue({ ok: true, data: [] })
    vi.spyOn(dispatchApi, 'getSimulationDispatch').mockResolvedValue({ ok: true, data: [] })
    vi.spyOn(unitsApi, 'getSimulationUnits').mockResolvedValue({ ok: true, data: [] })
    vi.spyOn(metricsApi, 'getSimulationMetrics').mockResolvedValue({
      simulation_id: 'SIM-TEST',
      current_step: 0,
      elapsed_minutes: 0,
      history: [],
    })
    vi.spyOn(metricsApi, 'listEvaluations').mockResolvedValue({ ok: true, data: [] })
    vi.spyOn(impactApi, 'getSimulationRecommendations').mockResolvedValue({
      ok: true,
      data: [
        {
          action_id: 'REC-LIVE-1',
          incident_id: 'INC-SIM-TEST',
          region_id: 'ZONE-C',
          priority: 'CRITICAL',
          recommended_action: 'Deploy flank unit',
          reason: 'Active fire inside zone',
          supporting_evidence: { classification: 'currently_affected', burning_cells: 2 },
          expected_benefit: 'Limits spread',
          potential_consequence_if_delayed: 'Escalation',
          authority_note: 'Decision support only',
          status: 'proposed',
          updated_by: null,
          created_at: '2026-12-22T06:00:00Z',
        },
      ],
    })
    const updateRecSpy = vi.spyOn(impactApi, 'updateRecommendationStatus').mockResolvedValue({
      ok: true,
      data: {
        action_id: 'REC-LIVE-1',
        incident_id: 'INC-SIM-TEST',
        region_id: 'ZONE-C',
        priority: 'CRITICAL',
        recommended_action: 'Deploy flank unit',
        reason: 'Active fire inside zone',
        supporting_evidence: { classification: 'currently_affected', burning_cells: 2 },
        expected_benefit: 'Limits spread',
        potential_consequence_if_delayed: 'Escalation',
        authority_note: 'Decision support only',
        status: 'acknowledged',
        updated_by: 'authorized_operator',
        created_at: '2026-12-22T06:00:00Z',
      },
    })
    const stepSpy = vi.spyOn(simApi, 'stepSimulation').mockResolvedValue({
      simulation_id: 'SIM-TEST',
      current_step: 1,
      elapsed_minutes: 10,
      is_running: true,
      is_completed: false,
      prediction_source: 'simulation_engine_estimate',
      fire_metrics: {
        total_burning_cells: 2,
        total_burned_cells: 1,
        total_burned_area_hectares: 1.0,
        suppressed_cells: 1,
      },
      changed_cells: [
        { row: 30, col: 24, fire_state: 'burned', suppressed: true },
        { row: 30, col: 25, fire_state: 'burning' },
      ],
      ai_assessments: {
        status: { exposure: 'unavailable', impact: 'unavailable' },
        exposure: {
          'FF-01': {
            available: false,
            status: 'unavailable',
            error: 'AI service unreachable',
            assessment: null,
          },
        },
        regional_impact: null,
      },
    })
    const pauseSpy = vi.spyOn(simApi, 'pauseSimulation').mockResolvedValue({
      simulation_id: 'SIM-TEST',
      status: 'paused',
      is_running: false,
      is_completed: false,
      current_step: 1,
      elapsed_minutes: 10,
    })
    const resetSpy = vi.spyOn(simApi, 'resetSimulation').mockResolvedValue({
      simulation_id: 'SIM-TEST',
      status: 'created',
      is_running: false,
      is_completed: false,
      current_step: 0,
      elapsed_minutes: 0,
      fire_metrics: {
        total_burning_cells: 1,
        total_burned_cells: 0,
        total_burned_area_hectares: 0,
        suppressed_cells: 0,
      },
    })

    render(<App />)

    const connectBtn = await screen.findByRole('button', { name: 'Connect Live Sim' })
    await user.click(connectBtn)

    await waitFor(() => {
      expect(screen.getByTestId('schematic-grid-canvas')).toBeInTheDocument()
    })
    expect(screen.getByText(/Live backend · Synthetic demo/i)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Step' }))
    await waitFor(() => {
      expect(screen.getByText('T+01 · Paused')).toBeInTheDocument()
    })
    expect(stepSpy).toHaveBeenCalledTimes(1)
    expect(pauseSpy).toHaveBeenCalledTimes(1)

    await user.click(screen.getByRole('button', { name: 'Dispatch & Alerts' }))
    expect(screen.getByTestId('exposure-aggregate-status')).toHaveTextContent('Unavailable')
    expect(screen.getByText('AI service unreachable')).toBeInTheDocument()
    expect(await screen.findByText('Active fire within 3 cells')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Acknowledge' }))
    await waitFor(() => {
      expect(screen.getByText('Acknowledged (incident_commander)')).toBeInTheDocument()
    })
    expect(ackAlertSpy).toHaveBeenCalledWith('SIM-TEST', 'ALT-LIVE-1', {
      acknowledged_by: 'incident_commander',
    })

    await user.click(screen.getByRole('button', { name: 'Impact & Actions' }))
    expect(screen.getByTestId('ai-impact-status')).toHaveTextContent('Unavailable')
    await user.click(screen.getByRole('button', { name: 'Re-assess Impact' }))
    expect(reassessSpy).toHaveBeenCalledTimes(1)
    expect(screen.getAllByText('Deploy flank unit').length).toBeGreaterThanOrEqual(1)
    await user.click(screen.getByRole('button', { name: 'Acknowledge' }))
    await waitFor(() => {
      expect(updateRecSpy).toHaveBeenCalledWith('SIM-TEST', 'REC-LIVE-1', {
        status: 'acknowledged',
        updated_by: 'authorized_operator',
      })
    })

    await user.click(screen.getByRole('button', { name: 'Command Overview' }))
    await user.click(screen.getByRole('button', { name: 'Reset' }))
    await waitFor(() => {
      expect(screen.getByText('T+00 · Paused')).toBeInTheDocument()
    })
    expect(resetSpy).toHaveBeenCalledTimes(1)

    await user.click(screen.getByRole('button', { name: 'Dispatch & Alerts' }))
    expect(screen.getByTestId('exposure-aggregate-status')).toHaveTextContent('Not run')

    await user.click(screen.getByRole('button', { name: 'Impact & Actions' }))
    expect(screen.getByTestId('ai-impact-status')).toHaveTextContent('Not run')
  })

  it('handles duplicate simulation ID (400) and 404 session loss gracefully', async () => {
    const user = userEvent.setup()

    vi.spyOn(simApi, 'createSimulation').mockRejectedValueOnce(
      new ApiError("Simulation ID 'SIM-DUP' already exists", { status: 400, code: 'HTTP_ERROR' })
    )

    render(<App />)
    const connectBtn = await screen.findByRole('button', { name: 'Connect Live Sim' })
    await user.click(connectBtn)

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/already exists/i)
    })

    vi.spyOn(simApi, 'createSimulation').mockResolvedValueOnce({
      simulation_id: 'SIM-OK',
      status: 'created',
      is_running: false,
      is_completed: false,
      current_step: 0,
      elapsed_minutes: 0,
      fire_metrics: { total_burning_cells: 1, total_burned_cells: 0, suppressed_cells: 0 },
    })
    vi.spyOn(gridApi, 'getSimulationGrid').mockResolvedValueOnce(makeGridResponse('SIM-OK', 0))
    vi.spyOn(impactApi, 'getSimulationImpact').mockResolvedValueOnce({ ok: true, data: null })
    vi.spyOn(dispatchApi, 'getSimulationAlerts').mockResolvedValueOnce({ ok: true, data: [] })
    vi.spyOn(dispatchApi, 'getSimulationStations').mockResolvedValueOnce({ ok: true, data: [] })
    vi.spyOn(dispatchApi, 'getSimulationDispatch').mockResolvedValueOnce({ ok: true, data: [] })
    vi.spyOn(unitsApi, 'getSimulationUnits').mockResolvedValueOnce({ ok: true, data: [] })
    vi.spyOn(metricsApi, 'getSimulationMetrics').mockResolvedValueOnce({ simulation_id: 'SIM-OK', history: [] })
    vi.spyOn(metricsApi, 'listEvaluations').mockResolvedValueOnce({ ok: true, data: [] })
    vi.spyOn(impactApi, 'getSimulationRecommendations').mockResolvedValueOnce({ ok: true, data: [] })
    await user.click(screen.getByRole('button', { name: 'Connect Live Sim' }))

    await waitFor(() => {
      expect(screen.getByTestId('schematic-grid-canvas')).toBeInTheDocument()
    })

    vi.spyOn(simApi, 'startSimulation').mockRejectedValueOnce(
      new ApiError("Simulation 'SIM-OK' not found", { status: 404, code: 'ENDPOINT_NOT_FOUND' })
    )
    await user.click(screen.getByRole('button', { name: 'Run' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/404/i)
    })
  })
})
