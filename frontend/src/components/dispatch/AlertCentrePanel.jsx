import { useState } from 'react'
import { formatDemoTimestamp } from '../../data/formatTimestamp'
import SeverityBadge from '../SeverityBadge'

const SEVERITIES = ['ALL', 'CRITICAL', 'HIGH', 'MODERATE', 'LOW']

export default function AlertCentrePanel({
  alerts = [],
  selectedAlertId,
  onSelectAlert,
  isDemonstration = true,
  onAcknowledgeAlert,
  onEvaluateAlerts,
  evaluating = false,
  ackPendingId = null,
  loading = false,
  error = null,
}) {
  const [severityFilter, setSeverityFilter] = useState('ALL')

  const filteredAlerts = alerts.filter((alert) =>
    severityFilter === 'ALL' ? true : alert.alert_severity === severityFilter
  )

  return (
    <section className="sheet-section">
      <div className="sheet-section-head">
        <h2>Alert centre</h2>
        <div style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
          <span>{filteredAlerts.length} of {alerts.length} alerts</span>
          {!isDemonstration && onEvaluateAlerts && (
            <button
              type="button"
              className="fl-btn"
              disabled={evaluating || loading}
              onClick={onEvaluateAlerts}
            >
              {evaluating ? 'Evaluating…' : 'Evaluate Alerts'}
            </button>
          )}
        </div>
      </div>

      <div className="fl-filter-row" role="group" aria-label="Filter alerts by severity">
        {SEVERITIES.map((sev) => (
          <button
            key={sev}
            type="button"
            className={`fl-filter-chip ${severityFilter === sev ? 'active' : ''}`}
            onClick={() => setSeverityFilter(sev)}
          >
            {sev}
          </button>
        ))}
      </div>

      {error && (
        <div className="fl-error-banner" role="alert">
          {error}
        </div>
      )}

      {loading ? (
        <div className="empty-state-note">Loading firefighter alerts…</div>
      ) : filteredAlerts.length === 0 ? (
        <div className="empty-state-note">No firefighter alerts match the selected filter.</div>
      ) : (
        <div className="fl-alert-list">
          {filteredAlerts.map((alert) => {
            const isSelected = selectedAlertId === alert.alert_id
            const isAcked = alert.acknowledgement_status === 'acknowledged'
            const distanceText =
              typeof alert.distance_to_fire_meters === 'number'
                ? `${alert.distance_to_fire_meters} m from perimeter`
                : 'Distance unavailable'

            return (
              <div
                key={alert.alert_id}
                className={`fl-alert-item ${isSelected ? 'selected' : ''}`}
                onClick={() => onSelectAlert?.(alert)}
              >
                <div className="fl-alert-top">
                  <div className="fl-alert-id-group">
                    <SeverityBadge severity={alert.alert_severity} />
                    <strong className="coord">{alert.firefighter_id}</strong>
                    <span className="fl-muted-inline">· {alert.assigned_station}</span>
                  </div>
                  <span className="coord fl-muted-inline">
                    R{String(alert.row).padStart(2, '0')}:C{String(alert.col).padStart(2, '0')}
                  </span>
                </div>

                <div className="fl-alert-meta">
                  <span>Incident: <span className="coord">{alert.incident_id}</span></span>
                  <span>·</span>
                  <span>{distanceText}</span>
                  <span>·</span>
                  <span className="coord" title={alert.timestamp}>
                    {formatDemoTimestamp(alert.timestamp)}
                  </span>
                </div>

                <div className="fl-alert-reason">{alert.alert_reason}</div>
                <div className="fl-alert-precaution">
                  <strong>Precaution:</strong> {alert.recommended_precaution}
                </div>

                <div className="fl-alert-footer">
                  <span className={`fl-ack-pill ${isAcked ? 'acked' : 'pending'}`}>
                    {isAcked
                      ? alert.acknowledged_by
                        ? `Acknowledged (${alert.acknowledged_by})`
                        : 'Acknowledged'
                      : 'Unacknowledged'}
                  </span>
                  {!isAcked && (
                    <div style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
                      {isDemonstration && (
                        <span className="fl-muted-inline">
                          Demo mode — backend ack unavailable
                        </span>
                      )}
                      <button
                        type="button"
                        className="fl-btn"
                        disabled={
                          isDemonstration ||
                          !onAcknowledgeAlert ||
                          ackPendingId === alert.alert_id
                        }
                        aria-disabled={
                          isDemonstration ||
                          !onAcknowledgeAlert ||
                          ackPendingId === alert.alert_id
                        }
                        title={
                          isDemonstration
                            ? 'Disabled in demonstration mode: requires confirmed backend acknowledgement endpoint'
                            : 'Acknowledge alert'
                        }
                        onClick={(e) => {
                          e.stopPropagation()
                          onAcknowledgeAlert?.(alert.alert_id)
                        }}
                      >
                        {ackPendingId === alert.alert_id ? 'Acknowledging…' : 'Acknowledge'}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}
