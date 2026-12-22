import { formatDemoTimestamp } from '../../data/formatTimestamp'
import SeverityBadge from '../SeverityBadge'

export default function ActionRecommendationCentre({
  recommendations = [],
  selectedRecId,
  onSelectRecommendation,
  isDemonstration = true,
  loading = false,
  error = null,
}) {
  return (
    <section className="sheet-section">
      <div className="sheet-section-head">
        <h2>Action recommendation centre</h2>
        <span>
          {recommendations.length} {isDemonstration ? 'demo records' : 'recommendations'}
        </span>
      </div>

      {error && (
        <div className="fl-error-banner" role="alert">
          {error}
        </div>
      )}

      {loading ? (
        <div className="empty-state-note">Loading recommendations…</div>
      ) : recommendations.length === 0 ? (
        <div className="empty-state-note">No emergency action recommendations available.</div>
      ) : (
        <div className="fl-rec-list">
          {recommendations.map((rec) => {
            const isSelected = selectedRecId === rec.recommendation_id
            return (
              <button
                key={rec.recommendation_id}
                type="button"
                className={`fl-rec-item ${isSelected ? 'selected' : ''}`}
                onClick={() => onSelectRecommendation?.(rec)}
              >
                <div className="fl-rec-top">
                  <SeverityBadge severity={rec.priority} />
                  <span className="coord fl-muted-inline">
                    {rec.status}
                    {isDemonstration ? ' (demo)' : ''}
                  </span>
                </div>
                <div className="fl-rec-title">{rec.action_title}</div>
                <div className="fl-rec-meta coord" title={rec.timestamp}>
                  {rec.recommendation_id} · {formatDemoTimestamp(rec.timestamp)}
                </div>
              </button>
            )
          })}
        </div>
      )}
    </section>
  )
}
