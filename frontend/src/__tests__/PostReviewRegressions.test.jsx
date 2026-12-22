import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import CommandOverview from '../components/CommandOverview'
import ImpactRecommendationsView from '../components/impact/ImpactRecommendationsView'
import { adaptFireMetrics } from '../api/adapters'
import { checkBackendHealth } from '../api/client'
import * as simApi from '../api/simulations'
import * as gridApi from '../api/grid'
import * as impactApi from '../api/impact'
import * as dispatchApi from '../api/dispatch'
import * as unitsApi from '../api/units'
import * as metricsApi from '../api/metrics'
import { MAP_CENTER } from '../data/demoWildfireData'
import {
  DEMO_DISPATCH_SUMMARY,
  DEMO_FIREFIGHTER_ALERTS,
  DEMO_STATIONS,
} from '../data/demoDispatchData'
import { DEMO_IMPACT_ASSESSMENT, DEMO_RECOMMENDATIONS } from '../data/demoImpactData'

vi.mock('../components/WildfireMapCanvas', () => ({
  default: ({ impactOverlays }) => (
    <div
      data-testid="wildfire-map-mock"
      data-actual={impactOverlays?.actualRegions?.length ?? 0}
      data-threatened={impactOverlays?.threatenedRegions?.length ?? 0}
      data-predicted={impactOverlays?.predictedRegions?.length ?? 0}
    />
  ),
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

function makeGridResponse(simId = 'SIM-RACE') {
  const cells = []
  for (let r = 0; r < 64; r++) {
    for (let c = 0; c < 64; c++) {
      cells.push({
        row: r,
        col: c,
        fire_state: r === 12 && c === 18 ? 'burning' : 'unburned',
        predicted_spread_probability: 0.0,
        risk_level: 'none',
        elevation_m: 1000,
        slope_degrees: 5,
        vegetation_density: 0.7,
        moisture: 0.25,
        wind_speed: 6.5,
        wind_direction_degrees: 110,
      })
    }
  }
  return {
    simulation_id: simId,
    current_step: 0,
    elapsed_minutes: 0,
    prediction_source: 'simulation_engine_estimate',
    data_source: 'synthetic_demo',
    is_demo: true,
    metadata: { rows: 64, cols: 64, cell_size_meters: 100, crs: null, origin: null },
    cells,
  }
}

describe('Post-review regression protections', () => {
  beforeEach(() => {
    checkBackendHealth.mockResolvedValue({ online: true, error: null })
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.clearAllMocks()
  })

  it('never renders static demo zones, demo units, or hardcoded weather in live CommandOverview', () => {
    render(
      <CommandOverview
        riskMatrix={new Uint8Array(4096)}
        simData={{
          state: new Uint8Array(4096),
          spreadProb: new Float32Array(4096),
          containmentMask: new Uint8Array(4096),
          cellDetails: [],
          metrics: adaptFireMetrics(
            {
              total_burning_cells: 2,
              total_burned_cells: 3,
              total_burned_area_hectares: 3.0,
              suppressed_cells: 1,
            },
            null,
            null,
            null,
            100
          ),
        }}
        timestep={3}
        simStatus="Paused"
        isLiveMode={true}
        liveMeta={{ dataSource: 'synthetic_demo', hasGeographicOrigin: false }}
        liveSimStatus={{ scenario_name: 'mudumalai_live_test' }}
        liveUnits={[]}
        liveBackendImpact={null}
      />
    )

    expect(screen.getByText('Weather unavailable')).toBeInTheDocument()
    expect(screen.queryByText(/9\.5 m\/s/i)).not.toBeInTheDocument()
    expect(screen.queryByText('Upper Ridge Crown')).not.toBeInTheDocument()
    expect(screen.queryByText('Engine 104')).not.toBeInTheDocument()
    expect(screen.getByText('No live regional zone assessment available.')).toBeInTheDocument()
    expect(
      screen.getByText('No live response units registered for this simulation.')
    ).toBeInTheDocument()
    expect(screen.getByText('5 ha (burned + active burning)')).toBeInTheDocument()
    expect(screen.getByText('3 ha')).toBeInTheDocument()
  })

  it('displays actual backend wind, units, and impact zones in live CommandOverview', () => {
    render(
      <CommandOverview
        riskMatrix={new Uint8Array(4096)}
        simData={{
          state: new Uint8Array(4096),
          spreadProb: new Float32Array(4096),
          containmentMask: new Uint8Array(4096),
          cellDetails: [{ wind_speed: 6.5, wind_direction_degrees: 110 }],
          metrics: adaptFireMetrics(
            { total_burning_cells: 1, total_burned_cells: 0, total_burned_area_hectares: 0 },
            null,
            null,
            null,
            100
          ),
        }}
        timestep={1}
        simStatus="Paused"
        isLiveMode={true}
        liveMeta={{ dataSource: 'synthetic_demo', hasGeographicOrigin: false }}
        liveSimStatus={{ scenario_name: 'live_test' }}
        liveUnits={[
          {
            unit_id: 'FF-LIVE-9',
            callsign: 'Ranger-9',
            station_id: 'STN-LIVE',
            status: 'deployed',
            assignment: { target_row: 12, target_col: 18 },
          },
        ]}
        liveBackendImpact={{
          all_regions: [
            {
              region_id: 'ZONE-LIVE-1',
              name: 'Live Forest Sector',
              classification: 'currently_affected',
              burning_cells: 1,
              burned_cells: 0,
              predicted_threat_cells: 2,
              is_demo_metadata: true,
            },
          ],
        }}
      />
    )

    expect(screen.getByText('Backend wind: 6.5 m/s @ 110° (cell 0,0)')).toBeInTheDocument()
    expect(screen.getByText('Ranger-9 (FF-LIVE-9)')).toBeInTheDocument()
    expect(screen.getByText(/Live Forest Sector/)).toBeInTheDocument()
    expect(screen.getByText('Unverified demo metadata')).toBeInTheDocument()
  })

  it('keeps Mudumalai demo geography internally consistent without Ooty/Nilgiri fixture leaks', () => {
    expect(MAP_CENTER).toEqual([11.6, 76.5])
    const serialized = JSON.stringify({
      DEMO_STATIONS,
      DEMO_FIREFIGHTER_ALERTS,
      DEMO_DISPATCH_SUMMARY,
      DEMO_IMPACT_ASSESSMENT,
      DEMO_RECOMMENDATIONS,
    })
    expect(serialized).not.toMatch(/Ooty|Coonoor|Kotagiri|Doddabetta|INC-NILGIRI|DSP-NILGIRI/)
    expect(serialized).toMatch(/Mudumalai/)
    expect(serialized).toMatch(/INC-MUD-DEMO-01/)
  })

  it('never leaks demo impact overlays when ImpactRecommendationsView is in live mode', () => {
    render(
      <ImpactRecommendationsView
        riskMatrix={new Uint8Array(4096)}
        simData={{}}
        isLiveMode={true}
        liveMeta={{ hasGeographicOrigin: true }}
        liveBackendImpact={null}
        liveRecommendations={[]}
      />
    )

    const map = screen.getByTestId('wildfire-map-mock')
    expect(map.getAttribute('data-actual')).toBe('0')
    expect(map.getAttribute('data-threatened')).toBe('0')
    expect(map.getAttribute('data-predicted')).toBe('0')
  })

  it('computes areaHectares using cell_size_meters instead of assuming 1 ha/cell', () => {
    const metrics = adaptFireMetrics(
      {
        total_burning_cells: 4,
        total_burned_cells: 2,
        total_burned_area_hectares: 0.5,
        suppressed_cells: 0,
      },
      null,
      null,
      null,
      50 // 50m x 50m = 0.25 ha/cell -> 4 burning cells = 1.0 ha
    )
    expect(metrics.burnedAreaHectares).toBe(0.5)
    expect(metrics.activeAreaHectares).toBe(1.0)
    expect(metrics.areaHectares).toBe(1.5)
  })

  it('ignores stale refreshLiveOperationalData responses after switching modes', async () => {
    const user = userEvent.setup()

    let resolveStaleAlerts
    const staleAlertsPromise = new Promise((resolve) => {
      resolveStaleAlerts = resolve
    })

    vi.spyOn(simApi, 'createSimulation').mockResolvedValueOnce({
      simulation_id: 'SIM-RACE-1',
      status: 'created',
      is_running: false,
      is_completed: false,
      current_step: 0,
      elapsed_minutes: 0,
      fire_metrics: { total_burning_cells: 1, total_burned_cells: 0, total_burned_area_hectares: 0 },
    })
    vi.spyOn(gridApi, 'getSimulationGrid').mockResolvedValueOnce(makeGridResponse('SIM-RACE-1'))
    vi.spyOn(impactApi, 'getSimulationImpact').mockResolvedValueOnce({ ok: true, data: null })
    vi.spyOn(impactApi, 'getSimulationRecommendations').mockResolvedValueOnce({ ok: true, data: [] })
    vi.spyOn(dispatchApi, 'getSimulationStations').mockResolvedValueOnce({ ok: true, data: [] })
    vi.spyOn(dispatchApi, 'getSimulationDispatch').mockResolvedValueOnce({ ok: true, data: [] })
    vi.spyOn(unitsApi, 'getSimulationUnits').mockResolvedValueOnce({ ok: true, data: [] })
    vi.spyOn(metricsApi, 'getSimulationMetrics').mockResolvedValueOnce({ simulation_id: 'SIM-RACE-1', history: [] })
    vi.spyOn(metricsApi, 'listEvaluations').mockResolvedValueOnce({ ok: true, data: [] })

    const alertsSpy = vi
      .spyOn(dispatchApi, 'getSimulationAlerts')
      .mockReturnValueOnce(staleAlertsPromise)

    render(<App />)

    await user.click(await screen.findByRole('button', { name: 'Connect Live Sim' }))
    await waitFor(() => {
      expect(alertsSpy).toHaveBeenCalledTimes(1)
    })

    // Switch back to Demo Mode while SIM-RACE-1 alerts request is still pending
    await user.click(await screen.findByRole('button', { name: 'Use Demo Mode' }))

    // Resolve stale SIM-RACE-1 request — MUST be ignored
    resolveStaleAlerts({
      ok: true,
      data: [
        {
          alert_id: 'ALT-STALE',
          incident_id: 'INC-SIM-RACE-1',
          firefighter_id: 'FF-STALE',
          station_id: 'STN-1',
          severity: 'CRITICAL',
          location: { row: 10, col: 10 },
          distance_to_fire_meters: 100,
          risk_reason: 'Stale alert should not appear',
          recommended_action: 'Ignore',
          acknowledgement_status: 'unacknowledged',
          created_at: '2026-12-22T07:00:00Z',
        },
      ],
    })

    await user.click(screen.getByRole('button', { name: 'Dispatch & Alerts' }))
    expect(screen.getByText('DEMONSTRATION DATA')).toBeInTheDocument()
    expect(screen.queryByText('Stale alert should not appear')).not.toBeInTheDocument()
  })
})
