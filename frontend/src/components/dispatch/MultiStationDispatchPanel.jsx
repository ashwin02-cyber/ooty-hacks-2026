import { useState } from 'react'
import { formatDemoTimestamp } from '../../data/formatTimestamp'
import SeverityBadge from '../SeverityBadge'

export default function MultiStationDispatchPanel({
  dispatch = null,
  isDemonstration = true,
  stations = [],
  dispatchPlans = [],
  defaultIncidentRow = null,
  defaultIncidentCol = null,
  coordinateSource = null,
  loading = false,
  error = null,
  actionPending = false,
  onCreateDispatchPlan,
  onApproveDispatchPlan,
}) {
  const [personnelRequired, setPersonnelRequired] = useState('12')
  const [incidentSeverity, setIncidentSeverity] = useState('HIGH')
  const [rowOverride, setRowOverride] = useState(null)
  const [colOverride, setColOverride] = useState(null)
  const [formError, setFormError] = useState(null)
  const [confirming, setConfirming] = useState(null)

  const effectiveRow =
    rowOverride !== null
      ? rowOverride
      : typeof defaultIncidentRow === 'number'
        ? String(defaultIncidentRow)
        : ''
  const effectiveCol =
    colOverride !== null
      ? colOverride
      : typeof defaultIncidentCol === 'number'
        ? String(defaultIncidentCol)
        : ''

  if (isDemonstration) {
    if (loading) {
      return (
        <section className="sheet-section">
          <div className="sheet-section-head">
            <h2>Multi-station dispatch</h2>
            <span>Loading…</span>
          </div>
          <div className="empty-state-note">Loading dispatch status…</div>
        </section>
      )
    }

    if (!dispatch) {
      return (
        <section className="sheet-section">
          <div className="sheet-section-head">
            <h2>Multi-station dispatch</h2>
            <span>No data</span>
          </div>
          <div className="empty-state-note">No active multi-station dispatch records.</div>
        </section>
      )
    }

    const demoStations = Array.isArray(dispatch.supporting_stations)
      ? dispatch.supporting_stations
      : []

    return (
      <section className="sheet-section">
        <div className="sheet-section-head">
          <h2>Multi-station dispatch</h2>
          <span className="coord">{dispatch.incident_id}</span>
        </div>

        <div className="situation-kv">
          <div>
            <span className="situation-kv-label">Requested</span>
            <span className="situation-kv-val">{dispatch.personnel_requested ?? '—'}</span>
          </div>
          <div>
            <span className="situation-kv-label">Assigned</span>
            <span className="situation-kv-val" style={{ color: '#27734f' }}>
              {dispatch.personnel_assigned ?? '—'}
            </span>
          </div>
          <div>
            <span className="situation-kv-label">Shortage</span>
            <span
              className="situation-kv-val"
              style={{ color: dispatch.remaining_shortage > 0 ? '#c4372d' : '#27734f' }}
            >
              {dispatch.remaining_shortage ?? '—'}
            </span>
          </div>
        </div>

        <dl className="incident-meta-grid" style={{ marginTop: 10, marginBottom: 12 }}>
          <dt>Dispatch status</dt>
          <dd className="coord">{dispatch.dispatch_status}</dd>
          <dt>Acknowledgement</dt>
          <dd className="coord">{dispatch.acknowledgement_status}</dd>
          <dt>Updated</dt>
          <dd className="coord" title={dispatch.timestamp}>
            {formatDemoTimestamp(dispatch.timestamp)}
          </dd>
        </dl>

        <table className="ops-table">
          <thead>
            <tr>
              <th>Supporting station</th>
              <th>Committed</th>
              <th style={{ textAlign: 'right' }}>Ack status</th>
            </tr>
          </thead>
          <tbody>
            {demoStations.map((stn) => (
              <tr key={stn.station_id}>
                <td className="cell-title">
                  {stn.station_name} <span className="coord fl-muted-inline">({stn.station_id})</span>
                </td>
                <td className="coord">{stn.personnel_committed}</td>
                <td style={{ textAlign: 'right' }} className="coord">
                  {stn.status}
                </td>
              </tr>
            ))}
            {demoStations.length === 0 && (
              <tr>
                <td colSpan={3} className="empty-state-note">
                  No supporting stations assigned.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
    )
  }

  return (
    <section className="sheet-section" aria-label="Stations and multi-station dispatch">
      <div className="sheet-section-head">
        <h2>Stations &amp; multi-station dispatch</h2>
        <span>{stations.length} stations · {dispatchPlans.length} plans</span>
      </div>

      {error && (
        <div className="fl-error-banner" role="alert">
          {error}
        </div>
      )}

      {loading ? (
        <div className="empty-state-note">Loading stations and dispatch plans…</div>
      ) : (
        <>
          <div style={{ width: '100%', overflowX: 'auto', marginBottom: 12 }}>
            <table className="ops-table">
              <thead>
                <tr>
                  <th>Station</th>
                  <th>Grid</th>
                  <th>Available / Total</th>
                  <th>Deployed</th>
                  <th style={{ textAlign: 'right' }}>Status</th>
                </tr>
              </thead>
              <tbody>
                {stations.map((stn) => (
                  <tr key={stn.station_id}>
                    <td className="cell-title">
                      {stn.station_name}{' '}
                      <span className="coord fl-muted-inline">({stn.station_id})</span>
                    </td>
                    <td className="coord">
                      R{String(stn.row ?? 0).padStart(2, '0')}:C{String(stn.col ?? 0).padStart(2, '0')}
                    </td>
                    <td className="coord">
                      {stn.available_personnel} / {stn.total_personnel}
                    </td>
                    <td className="coord">{stn.deployed_personnel}</td>
                    <td style={{ textAlign: 'right' }} className="coord">
                      {stn.station_status}
                    </td>
                  </tr>
                ))}
                {stations.length === 0 && (
                  <tr>
                    <td colSpan={5} className="empty-state-note">
                      No fire stations registered for this simulation.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {onCreateDispatchPlan && (
            <form
              className="fl-dispatch-form"
              noValidate
              onSubmit={(e) => {
                e.preventDefault()
                const parsedPersonnel = Number(personnelRequired)
                if (
                  personnelRequired.trim() === '' ||
                  !Number.isInteger(parsedPersonnel) ||
                  parsedPersonnel < 1 ||
                  parsedPersonnel > 500
                ) {
                  setFormError('Personnel required must be an integer between 1 and 500.')
                  return
                }
                const trimmedRow = effectiveRow.trim()
                const trimmedCol = effectiveCol.trim()
                if (trimmedRow === '' || trimmedCol === '') {
                  setFormError(
                    'Incident row and column are required (0–63). No default coordinates are substituted in live mode.'
                  )
                  return
                }
                const parsedRow = Number(trimmedRow)
                const parsedCol = Number(trimmedCol)
                if (
                  !Number.isInteger(parsedRow) ||
                  !Number.isInteger(parsedCol) ||
                  parsedRow < 0 ||
                  parsedRow > 63 ||
                  parsedCol < 0 ||
                  parsedCol > 63
                ) {
                  setFormError('Incident coordinates must be integers between 0 and 63.')
                  return
                }
                setFormError(null)
                onCreateDispatchPlan({
                  personnel_required: parsedPersonnel,
                  incident_severity: incidentSeverity,
                  incident_row: parsedRow,
                  incident_col: parsedCol,
                })
              }}
            >
              <label className="fl-form-field">
                <span>Personnel</span>
                <input
                  type="number"
                  min={1}
                  max={500}
                  value={personnelRequired}
                  onChange={(e) => {
                    setPersonnelRequired(e.target.value)
                    setFormError(null)
                  }}
                  className="fl-select-inline coord"
                  aria-label="Personnel required"
                />
              </label>
              <label className="fl-form-field">
                <span>Severity</span>
                <select
                  value={incidentSeverity}
                  onChange={(e) => setIncidentSeverity(e.target.value)}
                  className="fl-select-inline"
                  aria-label="Dispatch incident severity"
                >
                  <option value="CRITICAL">CRITICAL</option>
                  <option value="HIGH">HIGH</option>
                  <option value="MODERATE">MODERATE</option>
                  <option value="LOW">LOW</option>
                </select>
              </label>
              <label className="fl-form-field">
                <span>Row (0–63)</span>
                <input
                  type="number"
                  min={0}
                  max={63}
                  value={effectiveRow}
                  placeholder="Row"
                  onChange={(e) => {
                    setRowOverride(e.target.value)
                    setFormError(null)
                  }}
                  className="fl-select-inline coord"
                  aria-label="Incident row"
                />
              </label>
              <label className="fl-form-field">
                <span>Col (0–63)</span>
                <input
                  type="number"
                  min={0}
                  max={63}
                  value={effectiveCol}
                  placeholder="Col"
                  onChange={(e) => {
                    setColOverride(e.target.value)
                    setFormError(null)
                  }}
                  className="fl-select-inline coord"
                  aria-label="Incident col"
                />
              </label>
              <button
                type="submit"
                className="fl-btn primary"
                disabled={actionPending}
              >
                {actionPending ? 'Submitting…' : 'Create Dispatch Plan'}
              </button>
              <div className="fl-muted-inline" style={{ width: '100%' }}>
                {rowOverride !== null || colOverride !== null ? (
                  <>
                    Using operator-entered coordinates.{' '}
                    {typeof defaultIncidentRow === 'number' &&
                      typeof defaultIncidentCol === 'number' && (
                        <button
                          type="button"
                          className="text-link"
                          onClick={() => {
                            setRowOverride(null)
                            setColOverride(null)
                            setFormError(null)
                          }}
                        >
                          Use suggested (R{defaultIncidentRow}:C{defaultIncidentCol})
                        </button>
                      )}
                  </>
                ) : coordinateSource ? (
                  `Coordinates prefilled from ${coordinateSource} (R${defaultIncidentRow}:C${defaultIncidentCol}).`
                ) : (
                  'No active alert or burning cell coordinate available — enter Row and Col manually (0–63).'
                )}
              </div>
              {formError && (
                <div className="fl-error-banner" role="alert" style={{ width: '100%', marginTop: 4 }}>
                  {formError}
                </div>
              )}
            </form>
          )}

          {dispatchPlans.length === 0 ? (
            <div className="empty-state-note">
              No multi-station dispatch plans created yet.
            </div>
          ) : (
            <div className="fl-alert-list">
              {dispatchPlans.map((plan) => (
                <div
                  key={plan.dispatch_id}
                  className="fl-alert-item"
                  data-testid={`dispatch-plan-${plan.dispatch_id}`}
                >
                  <div className="fl-alert-top">
                    <div className="fl-alert-id-group">
                      <SeverityBadge severity={plan.incident_severity} />
                      <strong className="coord">{plan.dispatch_id}</strong>
                      <span className="coord fl-muted-inline">({plan.approval_status})</span>
                    </div>
                    {plan.created_at && (
                      <span className="coord fl-muted-inline" title={plan.created_at}>
                        {formatDemoTimestamp(plan.created_at)}
                      </span>
                    )}
                  </div>

                  <div className="fl-alert-meta">
                    <span>Required: <strong className="coord">{plan.personnel_required}</strong></span>
                    <span>·</span>
                    <span>Requested: <strong className="coord">{plan.personnel_requested}</strong></span>
                    <span>·</span>
                    <span>Assigned: <strong className="coord">{plan.personnel_assigned}</strong></span>
                    <span>·</span>
                    <span>Shortage: <strong className="coord">{plan.remaining_shortage}</strong></span>
                  </div>

                  {plan.notes && <div className="fl-alert-reason">{plan.notes}</div>}

                  {plan.supporting_stations.length > 0 && (
                    <div className="fl-muted-inline" style={{ marginBottom: 4 }}>
                      Stations:{' '}
                      {plan.supporting_stations
                        .map(
                          (s) =>
                            `${s.station_id} (req ${s.personnel_requested}${
                              typeof s.personnel_committed === 'number'
                                ? `, committed ${s.personnel_committed}`
                                : ''
                            })`
                        )
                        .join(', ')}
                    </div>
                  )}

                  {Array.isArray(plan.assigned_units) && plan.assigned_units.length > 0 && (
                    <div className="fl-muted-inline coord" style={{ marginBottom: 6 }}>
                      Assigned units: {plan.assigned_units.join(', ')}
                    </div>
                  )}

                  {plan.approval_status === 'pending_approval' && onApproveDispatchPlan && (
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
                      {confirming?.dispatchId === plan.dispatch_id ? (
                        <>
                          <button
                            type="button"
                            className="fl-btn primary"
                            disabled={actionPending}
                            onClick={() => {
                              const decision = confirming.decision
                              setConfirming(null)
                              onApproveDispatchPlan(plan.dispatch_id, decision)
                            }}
                          >
                            {actionPending
                              ? 'Submitting…'
                              : confirming.decision === 'approve'
                                ? 'Confirm Approve'
                                : 'Confirm Reject'}
                          </button>
                          <button
                            type="button"
                            className="fl-btn"
                            disabled={actionPending}
                            onClick={() => setConfirming(null)}
                          >
                            Cancel
                          </button>
                        </>
                      ) : (
                        <>
                          <button
                            type="button"
                            className="fl-btn primary"
                            disabled={actionPending}
                            onClick={() =>
                              setConfirming({ dispatchId: plan.dispatch_id, decision: 'approve' })
                            }
                          >
                            Approve
                          </button>
                          <button
                            type="button"
                            className="fl-btn"
                            disabled={actionPending}
                            onClick={() =>
                              setConfirming({ dispatchId: plan.dispatch_id, decision: 'reject' })
                            }
                          >
                            Reject
                          </button>
                        </>
                      )}
                    </div>
                  )}

                  {plan.approval_status !== 'pending_approval' && plan.approved_by && (
                    <div className="fl-muted-inline coord">
                      {plan.approval_status} by {plan.approved_by}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </section>
  )
}
