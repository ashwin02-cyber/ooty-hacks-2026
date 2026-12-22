import { formatDemoTimestamp } from '../../data/formatTimestamp'
import SeverityBadge from '../SeverityBadge'

const BACKEND_STATUS_ACTIONS = [
  { status: 'acknowledged', label: 'Acknowledge' },
  { status: 'escalated', label: 'Escalate' },
  { status: 'dismissed', label: 'Dismiss' },
]

export default function ExplainableDecisionPanel({
  recommendation,
  isDemonstration = true,
  onUpdateStatus,
  updatingStatus = false,
}) {
  if (!recommendation) {
    return (
      <section className="sheet-section">
        <div className="sheet-section-head">
          <h2>Explainable decision panel</h2>
          <span>None selected</span>
        </div>
        <div className="empty-state-note">
          Select a recommendation above to inspect supporting evidence and consequences.
        </div>
      </section>
    )
  }

  const evidence = Array.isArray(recommendation.supporting_evidence)
    ? recommendation.supporting_evidence
    : []

  return (
    <section className="sheet-section">
      <div className="sheet-section-head">
        <h2>Explainable decision panel</h2>
        <span className="coord">{recommendation.recommendation_id}</span>
      </div>

      <div className="fl-decision-header">
        <SeverityBadge severity={recommendation.priority} />
        <strong>{recommendation.action_title}</strong>
      </div>

      <dl className="kv-grid fl-decision-kv">
        <dt>Reason</dt>
        <dd>{recommendation.reason}</dd>
        <dt>Expected benefit</dt>
        <dd>{recommendation.expected_benefit}</dd>
        <dt>Potential consequences</dt>
        <dd>{recommendation.potential_consequences}</dd>
        <dt>Timestamp</dt>
        <dd className="coord" title={recommendation.timestamp}>
          {formatDemoTimestamp(recommendation.timestamp)}
        </dd>
      </dl>

      <div className="fl-evidence-block">
        <strong>Supporting evidence</strong>
        {evidence.length > 0 ? (
          <ul>
            {evidence.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        ) : (
          <div className="empty-state-note">No supporting evidence provided.</div>
        )}
      </div>

      {recommendation.authority_note && (
        <p className="fl-muted-inline" style={{ marginTop: 8, marginBottom: 0 }}>
          {recommendation.authority_note}
        </p>
      )}

      {!isDemonstration && onUpdateStatus && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
          {BACKEND_STATUS_ACTIONS.map((act) => (
            <button
              key={act.status}
              type="button"
              className="fl-btn"
              disabled={updatingStatus || recommendation.status === act.status}
              onClick={() => onUpdateStatus(recommendation.recommendation_id, act.status)}
            >
              {updatingStatus ? 'Updating…' : act.label}
            </button>
          ))}
        </div>
      )}

      {recommendation.incomplete_assessment_notes && (
        <div className="fl-incomplete-box" role="note" style={{ marginTop: 10 }}>
          <strong>Assessment note:</strong> {recommendation.incomplete_assessment_notes}
        </div>
      )}
    </section>
  )
}
