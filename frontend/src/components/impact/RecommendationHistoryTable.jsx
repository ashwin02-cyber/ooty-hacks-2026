import { useState } from 'react'
import { formatDemoTimestamp } from '../../data/formatTimestamp'
import SeverityBadge from '../SeverityBadge'

export default function RecommendationHistoryTable({
  recommendations = [],
  onSelectRecommendation,
  isDemonstration = true,
}) {
  const [statusFilter, setStatusFilter] = useState('all')

  const filtered = recommendations.filter((rec) =>
    statusFilter === 'all' ? true : rec.status === statusFilter
  )

  return (
    <section className="sheet-section">
      <div className="sheet-section-head">
        <h2>
          Recommendation history &amp; status{isDemonstration ? ' (demo)' : ''}
        </h2>
        <select
          aria-label="Filter recommendation history by status"
          className="fl-select-inline"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="all">All statuses</option>
          {isDemonstration ? (
            <>
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="executed">Executed</option>
              <option value="rejected">Rejected</option>
            </>
          ) : (
            <>
              <option value="proposed">Proposed</option>
              <option value="acknowledged">Acknowledged</option>
              <option value="escalated">Escalated</option>
              <option value="dismissed">Dismissed</option>
            </>
          )}
        </select>
      </div>

      <div style={{ width: '100%', overflowX: 'auto' }}>
        <table className="ops-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Priority</th>
              <th>Action</th>
              <th>Status</th>
              <th style={{ textAlign: 'right' }}>Timestamp</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((rec) => (
              <tr
                key={rec.recommendation_id}
                className={onSelectRecommendation ? 'clickable' : ''}
                onClick={() => onSelectRecommendation?.(rec)}
              >
                <td className="coord">{rec.recommendation_id}</td>
                <td><SeverityBadge severity={rec.priority} /></td>
                <td className="cell-title">{rec.action_title}</td>
                <td className="coord">
                  {rec.status}
                  {isDemonstration ? ' (demo)' : ''}
                </td>
                <td style={{ textAlign: 'right' }} className="coord" title={rec.timestamp}>
                  {formatDemoTimestamp(rec.timestamp)}
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={5} className="empty-state-note">
                  No recommendations match the selected status.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
