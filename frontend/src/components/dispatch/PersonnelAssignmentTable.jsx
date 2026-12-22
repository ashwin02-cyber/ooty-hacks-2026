import { useState } from 'react'

export default function PersonnelAssignmentTable({
  assignments = [],
  totalAssignedPersonnel = null,
  stationCount = null,
  isDemonstration = true,
  onSelectAssignment,
  onAllocateResources,
  allocationPlan = null,
  allocating = false,
}) {
  const [strategy, setStrategy] = useState('optimised')

  if (!isDemonstration) {
    const allocations = Array.isArray(allocationPlan?.allocations)
      ? allocationPlan.allocations
      : []

    return (
      <section className="sheet-section" aria-label="Backend response units">
        <div className="sheet-section-head">
          <h2>Response units</h2>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <span>{assignments.length} units</span>
            {onAllocateResources && (
              <>
                <select
                  aria-label="Allocation strategy"
                  className="fl-select-inline"
                  value={strategy}
                  onChange={(e) => setStrategy(e.target.value)}
                >
                  <option value="optimised">optimised</option>
                  <option value="baseline">baseline</option>
                </select>
                <button
                  type="button"
                  className="fl-btn"
                  disabled={allocating}
                  onClick={() => onAllocateResources(strategy)}
                >
                  {allocating ? 'Allocating…' : 'Allocate Units'}
                </button>
              </>
            )}
          </div>
        </div>

        {allocationPlan && (
          <div className="fl-incomplete-box" role="status" style={{ marginBottom: 10 }}>
            <strong>Allocation ({allocationPlan.strategy || strategy}):</strong>{' '}
            {allocationPlan.allocated_targets ?? allocations.length} allocated ·{' '}
            {allocationPlan.unallocated_targets ?? 0} unallocated
            {allocations.length > 0 && (
              <ul>
                {allocations.map((a, idx) => (
                  <li key={`${a.unit_id}-${idx}`} className="coord">
                    {a.unit_id} → R{a.target_row}:C{a.target_col}
                    {a.reason ? ` (${a.reason})` : ''}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        <div style={{ width: '100%', overflowX: 'auto' }}>
          <table className="ops-table">
            <thead>
              <tr>
                <th>Unit</th>
                <th>Station</th>
                <th>Grid</th>
                <th>Status</th>
                <th>Assignment</th>
                <th style={{ textAlign: 'right' }}>Resource</th>
              </tr>
            </thead>
            <tbody>
              {assignments.map((u) => (
                <tr key={u.unit_id}>
                  <td className="cell-title coord">
                    {u.callsign} <span className="fl-muted-inline">({u.unit_id})</span>
                  </td>
                  <td className="coord">{u.station_id || 'Unassigned'}</td>
                  <td className="coord">
                    R{String(u.row ?? 0).padStart(2, '0')}:C{String(u.col ?? 0).padStart(2, '0')}
                  </td>
                  <td className="coord">{u.status}</td>
                  <td className="coord">
                    {u.assignment
                      ? `R${u.assignment.target_row}:C${u.assignment.target_col}`
                      : 'None'}
                  </td>
                  <td style={{ textAlign: 'right' }} className="coord">
                    {typeof u.remaining_resource === 'number' && typeof u.capacity === 'number'
                      ? `${u.remaining_resource} / ${u.capacity}`
                      : '—'}
                  </td>
                </tr>
              ))}
              {assignments.length === 0 && (
                <tr>
                  <td colSpan={6} className="empty-state-note">
                    No response units registered for this simulation.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    )
  }

  const summaryText =
    typeof totalAssignedPersonnel === 'number' && typeof stationCount === 'number'
      ? `${assignments.length} tracked units · ${totalAssignedPersonnel} personnel across ${stationCount} stations`
      : `${assignments.length} units`

  return (
    <section className="sheet-section">
      <div className="sheet-section-head">
        <h2>Personnel assignments</h2>
        <span>{summaryText}</span>
      </div>

      <div style={{ width: '100%', overflowX: 'auto' }}>
        <table className="ops-table">
          <thead>
            <tr>
              <th>Firefighter</th>
              <th>Station</th>
              <th>Grid</th>
              <th>Status</th>
              <th style={{ textAlign: 'right' }}>Resource</th>
            </tr>
          </thead>
          <tbody>
            {assignments.map((row) => (
              <tr
                key={row.firefighter_id}
                className={onSelectAssignment ? 'clickable' : ''}
                onClick={() => onSelectAssignment?.(row)}
              >
                <td className="cell-title coord">{row.firefighter_id}</td>
                <td>{row.assigned_station}</td>
                <td className="coord">
                  R{String(row.row).padStart(2, '0')}:C{String(row.col).padStart(2, '0')}
                </td>
                <td className="coord">{row.status}</td>
                <td style={{ textAlign: 'right' }} className="coord">
                  {typeof row.remaining_resource === 'number' ? `${row.remaining_resource}%` : '—'}
                </td>
              </tr>
            ))}
            {assignments.length === 0 && (
              <tr>
                <td colSpan={5} className="empty-state-note">
                  No personnel assignments available.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
