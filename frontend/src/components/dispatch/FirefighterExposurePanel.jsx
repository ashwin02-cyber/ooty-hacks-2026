import SeverityBadge from '../SeverityBadge'
import { formatDemoTimestamp } from '../../data/formatTimestamp'

const STATUS_LABELS = {
  available: 'Available',
  partial: 'Partial',
  unavailable: 'Unavailable',
  error: 'Error',
  not_applicable: 'Not applicable',
  not_run: 'Not run',
}

export default function FirefighterExposurePanel({
  exposureData,
  currentStep = 0,
}) {
  const aggregateStatus = exposureData?.aggregateStatus || 'not_run'
  const units = Array.isArray(exposureData?.units) ? exposureData.units : []
  const statusLabel = STATUS_LABELS[aggregateStatus] || aggregateStatus

  return (
    <section className="sheet-section" aria-label="Firefighter exposure assessments">
      <div className="sheet-section-head">
        <h2>Firefighter exposure assessments</h2>
        <span className="coord" data-testid="exposure-aggregate-status">
          {statusLabel}
          {exposureData?.lastStep !== null && exposureData?.lastStep !== undefined
            ? ` · T+${String(exposureData.lastStep).padStart(2, '0')}`
            : ''}
        </span>
      </div>

      {exposureData?.fetchedAt && (
        <div className="fl-alert-meta" style={{ marginBottom: 8 }}>
          <span>Last assessment:</span>
          <span className="coord" title={exposureData.fetchedAt}>
            {formatDemoTimestamp(exposureData.fetchedAt)}
          </span>
          <span>·</span>
          <span className="coord">Current step T+{String(currentStep).padStart(2, '0')}</span>
        </div>
      )}

      {aggregateStatus === 'not_run' && (
        <div className="empty-state-note">
          Exposure assessment has not yet been produced. Advance at least one simulation step.
        </div>
      )}

      {aggregateStatus === 'not_applicable' && (
        <div className="empty-state-note">
          No firefighter units are registered for exposure assessment in this simulation.
        </div>
      )}

      {(aggregateStatus === 'unavailable' || aggregateStatus === 'error') && units.length === 0 && (
        <div className="fl-error-banner" role="alert">
          {aggregateStatus === 'unavailable'
            ? 'AI exposure service is unavailable or timed out. Simulation stepping continues unaffected.'
            : 'AI exposure assessment returned an error. Never treated as LOW risk.'}
        </div>
      )}

      {units.length > 0 && (
        <div className="fl-alert-list">
          {units.map((unit) => {
            if (!unit.available || !unit.assessment) {
              return (
                <div key={unit.unitId} className="fl-alert-item" data-testid={`exposure-unit-${unit.unitId}`}>
                  <div className="fl-alert-top">
                    <div className="fl-alert-id-group">
                      <span className="fl-ack-pill pending">{unit.status.toUpperCase()}</span>
                      <strong className="coord">{unit.unitId}</strong>
                    </div>
                  </div>
                  <div className="fl-error-banner" role="alert" style={{ marginTop: 6, marginBottom: 0 }}>
                    {unit.error || `Exposure assessment ${unit.status}. Assessment unavailable.`}
                  </div>
                </div>
              )
            }

            const a = unit.assessment
            const distText =
              typeof a.nearest_active_fire_distance_m === 'number'
                ? `${a.nearest_active_fire_distance_m.toFixed(1)} m`
                : 'Unavailable'
            const downwindText =
              a.is_downwind_of_fire === null
                ? 'Unavailable'
                : a.is_downwind_of_fire
                  ? 'Yes (downwind)'
                  : 'No'

            return (
              <div key={unit.unitId} className="fl-alert-item" data-testid={`exposure-unit-${unit.unitId}`}>
                <div className="fl-alert-top">
                  <div className="fl-alert-id-group">
                    <SeverityBadge severity={a.exposure_severity} />
                    <strong className="coord">{a.firefighter_id}</strong>
                    <span className="fl-muted-inline">
                      · {a.station_id || 'Unassigned station'}
                    </span>
                  </div>
                  <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                    {unit.isStale && (
                      <span className="fl-ack-pill pending" title="Assessment is older than current simulation step">
                        Stale (T+{String(a.simulation_step).padStart(2, '0')})
                      </span>
                    )}
                    <span className="coord fl-muted-inline">
                      R{String(a.firefighter_row).padStart(2, '0')}:C{String(a.firefighter_col).padStart(2, '0')}
                    </span>
                  </div>
                </div>

                <dl className="kv-grid" style={{ margin: '6px 0' }}>
                  <dt>Cell state (actual)</dt>
                  <dd className="coord">{a.firefighter_cell_state || 'Unavailable'}</dd>
                  <dt>Nearest fire</dt>
                  <dd className="coord">{distText}</dd>
                  <dt>Downwind of fire</dt>
                  <dd>{downwindText}</dd>
                  <dt>Heuristic score (not calibrated probability)</dt>
                  <dd className="coord">
                    {typeof a.heuristic_score === 'number' ? a.heuristic_score.toFixed(2) : 'Unavailable'}
                    {a.score_type ? ` · ${a.score_type}` : ''}
                  </dd>
                  <dt>Completeness</dt>
                  <dd className="coord">{a.assessment_completeness || 'Unavailable'}</dd>
                  <dt>Assessed at</dt>
                  <dd className="coord" title={unit.fetchedAt || undefined}>
                    T+{String(a.simulation_step).padStart(2, '0')}
                    {unit.fetchedAt ? ` · ${formatDemoTimestamp(unit.fetchedAt)}` : ''}
                  </dd>
                </dl>

                {a.recommended_precaution && (
                  <div className="fl-alert-precaution">
                    <strong>Precaution:</strong> {a.recommended_precaution}
                  </div>
                )}

                {a.reason_codes.length > 0 && (
                  <div className="fl-alert-meta">
                    <span>Reasons:</span>
                    <span className="coord">{a.reason_codes.join(', ')}</span>
                  </div>
                )}

                {(a.missing_data.length > 0 || a.limitations.length > 0) && (
                  <div className="fl-incomplete-box" style={{ marginTop: 6, marginBottom: 0 }}>
                    {a.missing_data.length > 0 && (
                      <div>
                        <strong>Missing data:</strong> {a.missing_data.join(', ')}
                      </div>
                    )}
                    {a.limitations.length > 0 && (
                      <div>
                        <strong>Limitations:</strong> {a.limitations.join(' ')}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}
