import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import MultiStationDispatchPanel from '../components/dispatch/MultiStationDispatchPanel'

describe('MultiStationDispatchPanel (Live Mode)', () => {
  it('renders stations, uses suggested coordinates, creates dispatch plan, and requires confirmation before approve or reject', async () => {
    const user = userEvent.setup()
    const onCreate = vi.fn()
    const onApprove = vi.fn()

    render(
      <MultiStationDispatchPanel
        isDemonstration={false}
        defaultIncidentRow={22}
        defaultIncidentCol={31}
        coordinateSource="selected alert ALT-1"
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
    expect(screen.getByText(/selected alert ALT-1/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Create Dispatch Plan' }))
    expect(onCreate).toHaveBeenCalledWith({
      personnel_required: 12,
      incident_severity: 'HIGH',
      incident_row: 22,
      incident_col: 31,
    })

    // First click opens confirmation; does not call onApprove yet
    await user.click(screen.getByRole('button', { name: 'Approve' }))
    expect(onApprove).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: 'Confirm Approve' }))
    expect(onApprove).toHaveBeenCalledWith('DSP-100', 'approve')
  })

  it('rejects missing, out-of-bounds, and invalid dispatch coordinates and personnel without substituting defaults', async () => {
    const user = userEvent.setup()
    const onCreate = vi.fn()

    render(
      <MultiStationDispatchPanel
        isDemonstration={false}
        stations={[]}
        dispatchPlans={[]}
        onCreateDispatchPlan={onCreate}
      />
    )

    // Missing coordinates
    await user.click(screen.getByRole('button', { name: 'Create Dispatch Plan' }))
    expect(onCreate).not.toHaveBeenCalled()
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Incident row and column are required (0–63).'
    )

    const rowInput = screen.getByLabelText('Incident row')
    const colInput = screen.getByLabelText('Incident col')
    const personnelInput = screen.getByLabelText('Personnel required')

    // Out-of-bounds coordinates
    await user.type(rowInput, '64')
    await user.type(colInput, '10')
    await user.click(screen.getByRole('button', { name: 'Create Dispatch Plan' }))
    expect(onCreate).not.toHaveBeenCalled()
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Incident coordinates must be integers between 0 and 63.'
    )

    // Invalid personnel
    await user.clear(rowInput)
    await user.type(rowInput, '15')
    await user.clear(personnelInput)
    await user.type(personnelInput, '0')
    await user.click(screen.getByRole('button', { name: 'Create Dispatch Plan' }))
    expect(onCreate).not.toHaveBeenCalled()
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Personnel required must be an integer between 1 and 500.'
    )

    // Valid values submit cleanly
    await user.clear(personnelInput)
    await user.type(personnelInput, '8')
    await user.click(screen.getByRole('button', { name: 'Create Dispatch Plan' }))
    expect(onCreate).toHaveBeenCalledWith({
      personnel_required: 8,
      incident_severity: 'HIGH',
      incident_row: 15,
      incident_col: 10,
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
