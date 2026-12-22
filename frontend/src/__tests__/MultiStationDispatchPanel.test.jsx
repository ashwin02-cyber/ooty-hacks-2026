import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import MultiStationDispatchPanel from '../components/dispatch/MultiStationDispatchPanel'

describe('MultiStationDispatchPanel (Live Mode)', () => {
  it('renders stations, creates dispatch plan, and requires confirmation before approve or reject', async () => {
    const user = userEvent.setup()
    const onCreate = vi.fn()
    const onApprove = vi.fn()

    render(
      <MultiStationDispatchPanel
        isDemonstration={false}
        stations={[
          {
            station_id: 'STN-NORTH',
            station_name: 'North Base',
            row: 10,
            col: 15,
            total_personnel: 16,
            available_personnel: 12,
            deployed_personnel: 4,
            station_status: 'operational',
          },
        ]}
        dispatchPlans={[
          {
            dispatch_id: 'DSP-100',
            incident_id: 'INC-SIM-1',
            incident_severity: 'HIGH',
            personnel_required: 12,
            personnel_requested: 12,
            personnel_assigned: 0,
            remaining_shortage: 0,
            approval_status: 'pending_approval',
            supporting_stations: [
              { station_id: 'STN-NORTH', personnel_requested: 12 },
            ],
            assigned_units: ['FF-01'],
            notes: 'Full staffing requirement can be met pending operator approval.',
            created_at: '2026-12-22T07:00:00Z',
          },
        ]}
        onCreateDispatchPlan={onCreate}
        onApproveDispatchPlan={onApprove}
      />
    )

    expect(screen.getByText('North Base')).toBeInTheDocument()
    expect(screen.getByText('12 / 16')).toBeInTheDocument()
    expect(screen.getByText('Assigned units: FF-01')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Create Dispatch Plan' }))
    expect(onCreate).toHaveBeenCalledWith({
      personnel_required: 12,
      incident_severity: 'HIGH',
      incident_row: undefined,
      incident_col: undefined,
      selectedAlert: null,
    })

    // First click opens confirmation; does not call onApprove yet
    await user.click(screen.getByRole('button', { name: 'Approve' }))
    expect(onApprove).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: 'Confirm Approve' }))
    expect(onApprove).toHaveBeenCalledWith('DSP-100', 'approve')
  })

  it('validates explicit incident coordinates and passes selectedAlert when provided', async () => {
    const user = userEvent.setup()
    const onCreate = vi.fn()

    render(
      <MultiStationDispatchPanel
        isDemonstration={false}
        stations={[]}
        dispatchPlans={[]}
        selectedAlert={{ alert_id: 'ALT-1', row: 14, col: 22 }}
        onCreateDispatchPlan={onCreate}
      />
    )

    const rowInput = screen.getByLabelText('Incident row')
    const colInput = screen.getByLabelText('Incident col')

    await user.type(rowInput, '70')
    await user.type(colInput, '10')
    await user.click(screen.getByRole('button', { name: 'Create Dispatch Plan' }))
    expect(screen.getByRole('alert')).toHaveTextContent(/integers between 0 and 63/i)
    expect(onCreate).not.toHaveBeenCalled()

    await user.clear(rowInput)
    await user.type(rowInput, '18')
    await user.click(screen.getByRole('button', { name: 'Create Dispatch Plan' }))
    expect(onCreate).toHaveBeenCalledWith({
      personnel_required: 12,
      incident_severity: 'HIGH',
      incident_row: 18,
      incident_col: 10,
      selectedAlert: { alert_id: 'ALT-1', row: 14, col: 22 },
    })
  })

  it('renders loading, empty, and error states cleanly', () => {
    render(
      <MultiStationDispatchPanel
        isDemonstration={false}
        stations={[]}
        dispatchPlans={[]}
        loading={false}
        error="Dispatch plan already approved"
      />
    )

    expect(screen.getByRole('alert')).toHaveTextContent('Dispatch plan already approved')
    expect(screen.getByText('No fire stations registered for this simulation.')).toBeInTheDocument()
    expect(screen.getByText('No multi-station dispatch plans created yet.')).toBeInTheDocument()
  })
})
