import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import DispatchAlertsView from '../components/dispatch/DispatchAlertsView'
import AlertCentrePanel from '../components/dispatch/AlertCentrePanel'
import MultiStationDispatchPanel from '../components/dispatch/MultiStationDispatchPanel'

vi.mock('../components/WildfireMapCanvas', () => ({
  default: ({ safetyOverlays }) => (
    <div
      data-testid="wildfire-map-mock"
      data-alerts={safetyOverlays?.alerts?.length ?? 0}
      data-stations={safetyOverlays?.stations?.length ?? 0}
    />
  ),
}))

describe('DispatchAlertsView', () => {
  it('renders clearly labelled Mudumalai demonstration data, alerts, dispatch shortage, and personnel table', () => {
    render(<DispatchAlertsView riskMatrix={new Uint8Array(4096)} simData={{}} />)

    expect(screen.getByText('DEMONSTRATION DATA')).toBeInTheDocument()
    expect(screen.getByText('Firefighter Safety & Dispatch')).toBeInTheDocument()
    expect(screen.getAllByText('FF-014').length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('120 m from perimeter')).toBeInTheDocument()
    expect(screen.getByText('Distance unavailable')).toBeInTheDocument()
    expect(screen.getByText('28')).toBeInTheDocument()
    expect(screen.getByText('22')).toBeInTheDocument()
    expect(screen.getByText('6')).toBeInTheDocument()
  })

  it('filters alerts by severity and keeps Acknowledge disabled in demonstration mode', async () => {
    const user = userEvent.setup()
    render(<DispatchAlertsView riskMatrix={new Uint8Array(4096)} simData={{}} />)

    await user.click(screen.getByRole('button', { name: 'CRITICAL' }))
    expect(screen.getByText('1 of 4 alerts')).toBeInTheDocument()

    const ackBtn = screen.getByRole('button', { name: 'Acknowledge' })
    expect(ackBtn).toBeDisabled()
  })

  it('never leaks demo overlays into live mode and prefills dispatch coords from active burning cell when no alert exists', () => {
    const state = new Uint8Array(4096)
    state[18 * 64 + 41] = 1 // burning at (18, 41)

    render(
      <DispatchAlertsView
        riskMatrix={new Uint8Array(4096)}
        simData={{ state }}
        isLiveMode={true}
        liveMeta={{ hasGeographicOrigin: true }}
        liveAlerts={[]}
        liveStations={[
          {
            station_id: 'STN-LIVE-1',
            station_name: 'Live Test Station',
            row: 12,
            col: 18,
            total_personnel: 10,
            available_personnel: 6,
            deployed_personnel: 4,
            station_status: 'operational',
          },
        ]}
        onCreateDispatchPlan={vi.fn()}
      />
    )

    const map = screen.getByTestId('wildfire-map-mock')
    expect(map.getAttribute('data-alerts')).toBe('0')
    expect(map.getAttribute('data-stations')).toBe('1')
    expect(screen.getByLabelText('Incident row')).toHaveValue(18)
    expect(screen.getByLabelText('Incident col')).toHaveValue(41)
    expect(screen.getByText(/active burning cell \(R18:C41\)/)).toBeInTheDocument()
  })

  it('renders loading, empty, and error states cleanly for subpanels', () => {
    render(
      <>
        <AlertCentrePanel alerts={[]} loading={false} error="Backend offline" />
        <MultiStationDispatchPanel dispatch={null} loading={false} />
      </>
    )

    expect(screen.getByRole('alert')).toHaveTextContent('Backend offline')
    expect(screen.getByText('No firefighter alerts match the selected filter.')).toBeInTheDocument()
    expect(screen.getByText('No active multi-station dispatch records.')).toBeInTheDocument()
  })
})
