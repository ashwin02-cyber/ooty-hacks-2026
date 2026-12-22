import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import CommandOverview from '../components/CommandOverview'
import DispatchAlertsView from '../components/dispatch/DispatchAlertsView'
import { DEMO_STATIONS, DEMO_DISPATCH_SUMMARY } from '../data/demoDispatchData'
import { DEMO_IMPACT_ASSESSMENT, DEMO_RECOMMENDATIONS } from '../data/demoImpactData'
import { DEMO_FIRE_ZONES, DEMO_RESPONSE_UNITS } from '../data/demoWildfireData'

vi.mock('../components/WildfireMapCanvas', () => ({
  default: ({ units, safetyOverlays }) => (
    <div
      data-testid="wildfire-map-mock"
      data-unit-count={units?.length ?? -1}
      data-alert-count={safetyOverlays?.alerts?.length ?? 0}
      data-station-count={safetyOverlays?.stations?.length ?? 0}
    />
  ),
}))

vi.mock('../components/SchematicGridCanvas', () => ({
  default: () => <div data-testid="schematic-grid-mock" />,
}))

describe('FIRELINE Review Corrections Regression Suite', () => {
  it('CommandOverview in Live Mode does not render static demo sectors, demo units, or hardcoded wind speed', () => {
    render(
      <CommandOverview
        riskMatrix={new Uint8Array(4096)}
        simData={{
          state: new Uint8Array(4096),
          containmentMask: new Uint8Array(4096),
          spreadProb: new Float32Array(4096),
          metrics: {
            activeCells: 2,
            burnedCells: 0,
            containedCells: 0,
            predictedCells: 1,
            areaHectares: 2,
            containmentPct: 0,
          },
        }}
        timestep={1}
        simStatus="Paused"
        isLiveMode={true}
        liveMeta={{ hasGeographicOrigin: false, dataSource: 'synthetic_demo' }}
        liveSimStatus={{ scenario_name: 'mudumalai_test', wind_speed: 6.4, wind_direction_deg: 110 }}
        liveUnits={[]}
        liveBackendImpact={null}
      />
    )

    expect(screen.queryByText('Upper Ridge Crown')).not.toBeInTheDocument()
    expect(screen.queryByText('Alpha Ground Crew')).not.toBeInTheDocument()
    expect(screen.queryByText(/9\.5 m\/s @ 80°/)).not.toBeInTheDocument()
    expect(screen.getByText(/6\.4 m\/s @ 110°/)).toBeInTheDocument()
    expect(screen.getByText('No active sector data available.')).toBeInTheDocument()
    expect(screen.getByText('No response units currently assigned.')).toBeInTheDocument()
  })

  it('DispatchAlertsView in Live Mode does not render demo dispatch summary or demo stations', () => {
    render(
      <DispatchAlertsView
        riskMatrix={new Uint8Array(4096)}
        simData={{
          state: new Uint8Array(4096),
          containmentMask: new Uint8Array(4096),
          spreadProb: new Float32Array(4096),
        }}
        isLiveMode={true}
        backendConnected={true}
        liveMeta={{ hasGeographicOrigin: false }}
        liveAlerts={[]}
        liveStations={[]}
        liveUnits={[]}
        liveDispatchPlans={[]}
      />
    )

    expect(screen.queryByText('DSP-MUDUMALAI-04')).not.toBeInTheDocument()
    expect(screen.queryByText(/Mudumalai West Range Station \(Demo\)/)).not.toBeInTheDocument()
    expect(screen.getByText('No fire stations registered for this simulation.')).toBeInTheDocument()
    expect(screen.getByText('No multi-station dispatch plans created yet.')).toBeInTheDocument()
  })

  it('demo data modules use consistent Mudumalai-region naming with no Ooty/Coonoor/Kotagiri/Nilgiri/Doddabetta/Shola labels', () => {
    const serialized = JSON.stringify({
      DEMO_STATIONS,
      DEMO_DISPATCH_SUMMARY,
      DEMO_IMPACT_ASSESSMENT,
      DEMO_RECOMMENDATIONS,
      DEMO_FIRE_ZONES,
      DEMO_RESPONSE_UNITS,
    })

    expect(serialized).not.toMatch(/Ooty|Coonoor|Kotagiri|Nilgiri|Doddabetta|Shola/i)
    expect(serialized).toMatch(/Mudumalai|Moyar|Theppakadu/i)
  })
})
