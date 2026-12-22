import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import {
  adaptFireMetrics,
  computeCellAreaHectares,
  isValidGridCoordinate,
  normalizeRegionBounds,
} from '../api/adapters'
import CommandOverview from '../components/CommandOverview'
import DispatchAlertsView from '../components/dispatch/DispatchAlertsView'
import MultiStationDispatchPanel from '../components/dispatch/MultiStationDispatchPanel'
import HistoryAnalyticsView from '../components/HistoryAnalyticsView'

vi.mock('../components/WildfireMapCanvas', () => ({
  default: ({ safetyOverlays }) => (
    <div
      data-testid="wildfire-map-mock"
      data-alert-count={safetyOverlays?.alerts?.length ?? 0}
      data-station-count={safetyOverlays?.stations?.length ?? 0}
    />
  ),
}))

vi.mock('../components/SchematicGridCanvas', () => ({
  default: () => <div data-testid="schematic-grid-mock" />,
}))

describe('FIRELINE Regression Corrections', () => {
  it('computes cell area in hectares across multiple cell sizes and rejects invalid metadata', () => {
    expect(computeCellAreaHectares(50)).toBe(0.25)
    expect(computeCellAreaHectares(100)).toBe(1)
    expect(computeCellAreaHectares(200)).toBe(4)
    expect(computeCellAreaHectares(0)).toBeNull()
    expect(computeCellAreaHectares(-100)).toBeNull()
    expect(computeCellAreaHectares(Number.NaN)).toBeNull()
    expect(computeCellAreaHectares(undefined)).toBeNull()
  })

  it('keeps active and burned areas separate and does not add raw cell counts to hectares when cell size is missing', () => {
    const metrics100 = adaptFireMetrics(
      {
        total_burning_cells: 4,
        total_burned_cells: 6,
        total_burned_area_hectares: 6,
        suppressed_cells: 2,
      },
      null,
      null,
      null,
      100
    )
    expect(metrics100.activeAreaHectares).toBe(4)
    expect(metrics100.burnedAreaHectares).toBe(6)
    expect(metrics100.areaHectares).toBe(10)

    const metrics50 = adaptFireMetrics(
      {
        total_burning_cells: 4,
        total_burned_cells: 8,
        total_burned_area_hectares: 2,
        suppressed_cells: 0,
      },
      null,
      null,
      null,
      50
    )
    expect(metrics50.activeAreaHectares).toBe(1)
    expect(metrics50.burnedAreaHectares).toBe(2)
    expect(metrics50.areaHectares).toBe(3)

    const missingSize = adaptFireMetrics(
      {
        total_burning_cells: 4,
        total_burned_cells: 6,
        total_burned_area_hectares: 6,
      },
      null,
      null,
      null,
      null
    )
    expect(missingSize.activeAreaHectares).toBeNull()
    expect(missingSize.burnedAreaHectares).toBe(6)
    expect(missingSize.areaHectares).toBeNull()
  })

  it('CommandOverview never displays raw cell counts as hectares when area metadata is missing', () => {
    render(
      <CommandOverview
        riskMatrix={new Uint8Array(4096)}
        simData={{
          state: new Uint8Array(4096),
          containmentMask: new Uint8Array(4096),
          spreadProb: new Float32Array(4096),
          metrics: {
            activeCells: 4,
            burnedCells: 6,
            containedCells: 0,
            predictedCells: 2,
            activeAreaHectares: null,
            burnedAreaHectares: null,
            predictedAreaHectares: null,
            areaHectares: null,
            containmentPct: 0,
          },
        }}
        timestep={1}
        simStatus="Paused"
        isLiveMode={true}
        liveMeta={{ hasGeographicOrigin: false, dataSource: 'synthetic_demo' }}
      />
    )

    expect(screen.getByText('Area unavailable')).toBeInTheDocument()
    expect(screen.getByText('4 cells')).toBeInTheDocument()
    expect(screen.getByText('6 cells')).toBeInTheDocument()
    expect(screen.getByText('+2 cells')).toBeInTheDocument()
  })

  it('validates personnel_required strictly as an integer between 1 and 500', async () => {
    const user = userEvent.setup()
    const onCreate = vi.fn()

    render(
      <MultiStationDispatchPanel
        isDemonstration={false}
        stations={[]}
        dispatchPlans={[]}
        selectedAlert={{ alert_id: 'ALT-1', row: 10, col: 12 }}
        onCreateDispatchPlan={onCreate}
      />
    )

    const input = screen.getByLabelText('Personnel required')

    for (const bad of ['0', '501', '12.5']) {
      await user.clear(input)
      await user.type(input, bad)
      await user.click(screen.getByRole('button', { name: 'Create Dispatch Plan' }))
      expect(screen.getByRole('alert')).toHaveTextContent(/integer between 1 and 500/i)
      expect(onCreate).not.toHaveBeenCalled()
    }

    await user.clear(input)
    await user.type(input, '1')
    await user.click(screen.getByRole('button', { name: 'Create Dispatch Plan' }))
    await waitFor(() =>
      expect(onCreate).toHaveBeenCalledWith(
        expect.objectContaining({ personnel_required: 1 })
      )
    )

    await user.clear(input)
    await user.type(input, '500')
    await user.click(screen.getByRole('button', { name: 'Create Dispatch Plan' }))
    await waitFor(() =>
      expect(onCreate).toHaveBeenCalledWith(
        expect.objectContaining({ personnel_required: 500 })
      )
    )
  })

  it('validates grid coordinates and displays live overlay counts and partial API errors', () => {
    expect(isValidGridCoordinate(0, 63)).toBe(true)
    expect(isValidGridCoordinate(-1, 10)).toBe(false)
    expect(isValidGridCoordinate(64, 10)).toBe(false)
    expect(isValidGridCoordinate(10.5, 10)).toBe(false)
    expect(isValidGridCoordinate(Number.NaN, 0)).toBe(false)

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
        liveMeta={{ hasGeographicOrigin: true }}
        liveAlerts={[
          { alert_id: 'A-1', firefighter_id: 'FF-1', alert_severity: 'HIGH', status: 'unacknowledged', row: 10, col: 10 },
          { alert_id: 'A-2', firefighter_id: 'FF-2', alert_severity: 'LOW', status: 'unacknowledged', row: 99, col: -2 },
        ]}
        liveStations={[
          { station_id: 'STN-1', station_name: 'Live Station 1', row: 5, col: 5, total_personnel: 10, available_personnel: 8, deployed_personnel: 2, station_status: 'operational' },
        ]}
        unitsError="Failed to load units"
        stationsError={null}
      />
    )

    expect(screen.getByText('Safety alerts (2)')).toBeInTheDocument()
    expect(screen.getByText('Stations (1)')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Failed to load units')
  })

  it('surfaces metricsError explicitly in HistoryAnalyticsView Live Mode', () => {
    render(
      <HistoryAnalyticsView
        isLiveMode={true}
        backendConnected={true}
        liveMetrics={null}
        metricsError="Failed to load metrics"
      />
    )

    expect(screen.getByRole('alert')).toHaveTextContent('Failed to load metrics')
  })

  it('normalizes backend/demo region bounds safely and rejects invalid or inverted bounds', () => {
    expect(
      normalizeRegionBounds({ row_start: 4, row_end: 22, col_start: 10, col_end: 34 })
    ).toEqual({ min_row: 4, max_row: 22, min_col: 10, max_col: 34 })

    expect(
      normalizeRegionBounds({ min_row: 1, max_row: 5, min_col: 2, max_col: 8 })
    ).toEqual({ min_row: 1, max_row: 5, min_col: 2, max_col: 8 })

    expect(normalizeRegionBounds({ row_start: 20, row_end: 5, col_start: 0, col_end: 4 })).toBeNull()
    expect(normalizeRegionBounds({ row_start: 0, row_end: 64, col_start: 0, col_end: 4 })).toBeNull()
    expect(normalizeRegionBounds({ row_start: 1.5, row_end: 5, col_start: 0, col_end: 4 })).toBeNull()
    expect(normalizeRegionBounds(null)).toBeNull()
  })

  it('CommandOverview never displays live sector burning_cells as hectares when area metadata is missing', () => {
    render(
      <CommandOverview
        riskMatrix={new Uint8Array(4096)}
        simData={{
          state: new Uint8Array(4096),
          containmentMask: new Uint8Array(4096),
          spreadProb: new Float32Array(4096),
          metrics: {
            activeCells: 4,
            burnedCells: 0,
            containedCells: 0,
            predictedCells: 0,
            activeAreaHectares: null,
            burnedAreaHectares: null,
            predictedAreaHectares: null,
            areaHectares: null,
            cellSizeMeters: null,
            containmentPct: 0,
          },
        }}
        timestep={1}
        simStatus="Paused"
        isLiveMode={true}
        liveMeta={{ hasGeographicOrigin: false, dataSource: 'synthetic_demo', cellSizeMeters: null }}
        liveBackendImpact={{
          all_regions: [
            { region_id: 'ZONE-TEST', name: 'Test Sector', severity: 'HIGH', burning_cells: 7 },
          ],
        }}
      />
    )

    expect(screen.getByText('Test Sector')).toBeInTheDocument()
    expect(screen.getByText('7 cells')).toBeInTheDocument()
    expect(screen.queryByText('7 ha')).not.toBeInTheDocument()
  })
})
