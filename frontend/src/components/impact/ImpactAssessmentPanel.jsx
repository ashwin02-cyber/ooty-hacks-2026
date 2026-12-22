function formatExposure(val) {
  if (val === null || val === undefined || val === '') {
    return { text: 'Incomplete — unavailable', isMissing: true }
  }
  return { text: String(val), isMissing: false }
}

function RegionGroup({ title, badge, regions, onSelectRegion }) {
  return (
    <div className="fl-region-group">
      <div className="fl-region-group-head">
        <strong>{title}</strong>
        <span className="fl-muted-inline">{badge} · {regions.length}</span>
      </div>

      {regions.length === 0 ? (
        <div className="empty-state-note">No regions in this category.</div>
      ) : (
        regions.map((reg) => {
          const res = formatExposure(reg.residential_exposure)
          const env = formatExposure(reg.environmental_exposure)
          const inf = formatExposure(reg.infrastructure_exposure)
          const hum = formatExposure(reg.human_exposure)

          return (
            <div
              key={reg.region_id}
              className="fl-region-card clickable"
              onClick={() => onSelectRegion?.(reg)}
            >
              <div className="fl-region-card-head">
                <span className="cell-title">{reg.region_name}</span>
                <span className="coord fl-muted-inline">
                  {reg.prediction_step || reg.region_id}
                </span>
              </div>
              <dl className="kv-grid fl-exposure-grid">
                <dt>Residential</dt>
                <dd className={res.isMissing ? 'fl-missing-val' : ''}>{res.text}</dd>
                <dt>Environmental</dt>
                <dd className={env.isMissing ? 'fl-missing-val' : ''}>{env.text}</dd>
                <dt>Infrastructure</dt>
                <dd className={inf.isMissing ? 'fl-missing-val' : ''}>{inf.text}</dd>
                <dt>Human</dt>
                <dd className={hum.isMissing ? 'fl-missing-val' : ''}>{hum.text}</dd>
              </dl>
            </div>
          )
        })
      )}
    </div>
  )
}

export default function ImpactAssessmentPanel({
  impact,
  onSelectRegion,
  loading = false,
}) {
  if (loading) {
    return (
      <section className="sheet-section">
        <div className="sheet-section-head">
          <h2>Regional impact assessment</h2>
          <span>Loading…</span>
        </div>
        <div className="empty-state-note">Loading regional impact assessment…</div>
      </section>
    )
  }

  if (!impact) {
    return (
      <section className="sheet-section">
        <div className="sheet-section-head">
          <h2>Regional impact assessment</h2>
          <span>No data</span>
        </div>
        <div className="empty-state-note">No regional impact assessment available.</div>
      </section>
    )
  }

  return (
    <section className="sheet-section">
      <div className="sheet-section-head">
        <h2>Regional impact assessment</h2>
        <span>{impact.assessment_complete ? 'Complete' : 'Partial assessment'}</span>
      </div>

      {!impact.assessment_complete && Array.isArray(impact.incomplete_reasons) && impact.incomplete_reasons.length > 0 && (
        <div className="fl-incomplete-box" role="note">
          <strong>Incomplete assessment indicators:</strong>
          <ul>
            {impact.incomplete_reasons.map((reason, idx) => (
              <li key={idx}>{reason}</li>
            ))}
          </ul>
        </div>
      )}

      <RegionGroup
        title="Actual affected regions"
        badge="Verified"
        regions={impact.actual_affected_regions || []}
        onSelectRegion={onSelectRegion}
      />

      <RegionGroup
        title="Currently threatened regions"
        badge="Active perimeter"
        regions={impact.threatened_regions || []}
        onSelectRegion={onSelectRegion}
      />

      <RegionGroup
        title="Predicted future exposure"
        badge="AI forecast"
        regions={impact.predicted_exposure_regions || []}
        onSelectRegion={onSelectRegion}
      />
    </section>
  )
}
