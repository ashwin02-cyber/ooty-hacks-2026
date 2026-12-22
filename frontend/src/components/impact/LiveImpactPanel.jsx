import SeverityBadge from '../SeverityBadge'
import { formatDemoTimestamp } from '../../data/formatTimestamp'

const AI_STATUS_LABELS = {
  available: 'Available',
  unavailable: 'Unavailable',
  error: 'Error',
  not_applicable: 'Not applicable',
  not_run: 'Not run',
}

function ZoneReportGroup({ title, badge, zones, predictionSource }) {
  return (
    <div className="fl-region-group">
      <div className="fl-region-group-head">
        <strong>{title}</strong>
        <span className="fl-muted-inline">{badge} · {zones.length}</span>
      </div>

      {zones.length === 0 ? (
        <div className="empty-state-note">No regions in this category.</div>
      ) : (
        zones.map((zone) => {
          const popCount = zone.consequences?.human_and_residential?.population_count
          const roadAcc = zone.consequences?.infrastructure?.road_accessibility
          const smokeStatus = zone.consequences?.smoke_and_air_quality?.data_status

          return (
            <div key={zone.region_id} className="fl-region-card" data-testid={`zone-${zone.region_id}`}>
              <div className="fl-region-card-head">
                <span className="cell-title">
                  {zone.name}{' '}
                  <span className="coord fl-muted-inline">({zone.region_id})</span>
                </span>
                <span className="coord fl-muted-inline">
                  {zone.is_demo_metadata ? 'Unverified demo metadata' : zone.category}
                </span>
              </div>

              <dl className="kv-grid fl-exposure-grid">
                <dt>Grid bounds</dt>
                <dd className="coord">
                  R{zone.bounds?.row_start ?? '?'}–{zone.bounds?.row_end ?? '?'} : C
                  {zone.bounds?.col_start ?? '?'}–{zone.bounds?.col_end ?? '?'}
                </dd>
                <dt>Fire cells</dt>
                <dd className="coord">
                  {zone.burning_cells} burning · {zone.burned_cells} burned · {zone.predicted_threat_cells} threatened
                </dd>
                <dt>
                  {predictionSource === 'simulation_engine_estimate'
                    ? 'Engine spread est.'
                    : 'Max spread prob.'}
                </dt>
                <dd className="coord">
                  {typeof zone.max_predicted_spread_probability === 'number'
                    ? `${Math.round(zone.max_predicted_spread_probability * 100)}%`
                    : 'Unavailable'}
                </dd>
                <dt>Distance to fire</dt>
                <dd className="coord">
                  {typeof zone.distance_to_active_fire_meters === 'number'
                    ? `${zone.distance_to_active_fire_meters} m`
                    : 'Unavailable'}
                </dd>
                <dt>Residential / human</dt>
                <dd className="fl-missing-val">
                  {popCount === null || popCount === undefined
                    ? 'Population data unavailable'
                    : `${popCount} residents`}
                </dd>
                <dt>Infrastructure</dt>
                <dd className="fl-missing-val">
                  {roadAcc === 'unverified_no_road_graph'
                    ? 'Road accessibility unverified'
                    : roadAcc || 'Unverified'}
                </dd>
                <dt>Smoke &amp; air quality</dt>
                <dd className="fl-missing-val">
                  {smokeStatus === 'unmodelled'
                    ? 'Smoke and air quality not modelled'
                    : smokeStatus || 'Unmodelled'}
                </dd>
              </dl>
            </div>
          )
        })
      )}
    </div>
  )
}

export default function LiveImpactPanel({
  backendImpact,
  aiImpact,
  currentStep = 0,
  loading = false,
  error = null,
  onReassessImpact,
}) {
  const aiStatus = aiImpact?.aggregateStatus || 'not_run'
  const aiStatusLabel = AI_STATUS_LABELS[aiStatus] || aiStatus

  return (
    <>
      {/* 1. Authoritative Backend Regional Impact Assessment */}
      <section className="sheet-section" aria-label="Backend regional impact assessment">
        <div className="sheet-section-head">
          <h2>Authoritative regional impact</h2>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
            {backendImpact?.overall_severity && (
              <SeverityBadge severity={backendImpact.overall_severity} />
            )}
            <button
              type="button"
              className="fl-btn"
              onClick={onReassessImpact}
              disabled={loading || !onReassessImpact}
            >
              {loading ? 'Assessing…' : 'Re-assess Impact'}
            </button>
          </div>
        </div>

        {error && (
          <div className="fl-error-banner" role="alert">
            {error}
          </div>
        )}

        {!backendImpact ? (
          <div className="empty-state-note">
            {loading ? 'Loading regional impact assessment…' : 'No backend regional impact assessment loaded.'}
          </div>
        ) : (
          <>
            <div className="fl-alert-meta" style={{ marginBottom: 8 }}>
              <span className="coord">
                Step T+{String(backendImpact.step).padStart(2, '0')} ({backendImpact.elapsed_minutes} min)
              </span>
              <span>·</span>
              <span className="coord">Source: {backendImpact.prediction_source}</span>
              {backendImpact.created_at && (
                <>
                  <span>·</span>
                  <span className="coord" title={backendImpact.created_at}>
                    {formatDemoTimestamp(backendImpact.created_at)}
                  </span>
                </>
              )}
            </div>

            <div className="situation-kv" style={{ marginBottom: 10 }}>
              <div>
                <span className="situation-kv-label">Burning</span>
                <span className="situation-kv-val" style={{ color: '#c4372d' }}>
                  {backendImpact.summary.total_burning_cells} cells
                </span>
              </div>
              <div>
                <span className="situation-kv-label">Burned area</span>
                <span className="situation-kv-val">
                  {backendImpact.summary.total_burned_area_hectares} ha
                </span>
              </div>
              <div>
                <span className="situation-kv-label">Affected / Threat</span>
                <span className="situation-kv-val">
                  {backendImpact.summary.currently_affected_count} / {backendImpact.summary.predicted_affected_count} zones
                </span>
              </div>
            </div>

            {backendImpact.data_completeness_notice && (
              <div className="fl-incomplete-box" role="note">
                <strong>Simulation-grid assessment notice:</strong> {backendImpact.data_completeness_notice}
              </div>
            )}

            <ZoneReportGroup
              title="Currently affected regions"
              badge="Active / Burned"
              zones={backendImpact.currently_affected_regions}
              predictionSource={backendImpact.prediction_source}
            />
            <ZoneReportGroup
              title="Predicted affected regions"
              badge={backendImpact.prediction_source === 'simulation_engine_estimate' ? 'Engine est.' : 'Predicted'}
              zones={backendImpact.predicted_affected_regions}
              predictionSource={backendImpact.prediction_source}
            />
            <ZoneReportGroup
              title="Potentially vulnerable regions"
              badge="Buffer radius"
              zones={backendImpact.potentially_vulnerable_regions}
              predictionSource={backendImpact.prediction_source}
            />

            {backendImpact.authority_disclaimer && (
              <p className="fl-muted-inline" style={{ marginTop: 10, marginBottom: 0 }}>
                {backendImpact.authority_disclaimer}
              </p>
            )}
          </>
        )}
      </section>

      {/* 2. Supplementary AI Regional Impact (from POST /step) */}
      <section className="sheet-section" aria-label="Supplementary AI regional impact">
        <div className="sheet-section-head">
          <h2>AI regional impact (supplementary)</h2>
          <span className="coord" data-testid="ai-impact-status">
            {aiStatusLabel}
            {aiImpact?.isStale && aiImpact?.assessment?.simulation_step !== null
              ? ` · Stale (T+${String(aiImpact.assessment.simulation_step).padStart(2, '0')})`
              : ''}
          </span>
        </div>

        {aiStatus === 'not_run' && (
          <div className="empty-state-note">
            AI regional impact has not yet been produced. Advance at least one simulation step.
          </div>
        )}

        {aiStatus === 'not_applicable' && (
          <div className="empty-state-note">
            AI regional impact is not applicable for this simulation configuration.
          </div>
        )}

        {(aiStatus === 'unavailable' || aiStatus === 'error') && (
          <div className="fl-error-banner" role="alert">
            {aiImpact?.error ||
              (aiStatus === 'unavailable'
                ? 'AI regional impact service is unavailable or timed out. Backend impact remains authoritative.'
                : 'AI regional impact returned an error. Never treated as LOW risk.')}
          </div>
        )}

        {aiImpact?.available && aiImpact.assessment && (
          <>
            <div className="fl-alert-meta" style={{ marginBottom: 8 }}>
              <span className="coord">
                Step T+{String(aiImpact.assessment.simulation_step).padStart(2, '0')}
              </span>
              <span>·</span>
              <span className="coord">Current T+{String(currentStep).padStart(2, '0')}</span>
              {aiImpact.fetchedAt && (
                <>
                  <span>·</span>
                  <span className="coord" title={aiImpact.fetchedAt}>
                    {formatDemoTimestamp(aiImpact.fetchedAt)}
                  </span>
                </>
              )}
            </div>

            <div className="fl-incomplete-box" role="note">
              <div>
                <strong>Completeness:</strong> {aiImpact.assessment.assessment_completeness} ·{' '}
                {aiImpact.assessment.region_assessments.some((r) => r.asset_assessment_complete === false)
                  ? 'Regional asset assessment incomplete'
                  : 'Asset assessment complete'}
              </div>
              {aiImpact.assessment.missing_data.length > 0 && (
                <div>
                  <strong>Missing data:</strong> {aiImpact.assessment.missing_data.join(', ')}
                </div>
              )}
              {aiImpact.assessment.limitations.length > 0 && (
                <div>
                  <strong>Limitations:</strong> {aiImpact.assessment.limitations.join(' ')}
                </div>
              )}
            </div>

            {aiImpact.assessment.region_assessments.map((reg) => (
              <div key={reg.region_id} className="fl-region-card">
                <div className="fl-region-card-head">
                  <span className="cell-title coord">{reg.region_id}</span>
                  <span className="coord fl-muted-inline">
                    {reg.region_type} · {reg.exposure_classification}
                  </span>
                </div>
                <dl className="kv-grid fl-exposure-grid">
                  <dt>Affected area</dt>
                  <dd className="coord">{reg.already_affected_area_ha} ha ({reg.already_affected_cells_count} cells)</dd>
                  <dt>Threatened area</dt>
                  <dd className="coord">{reg.currently_threatened_area_ha} ha ({reg.currently_threatened_cells_count} cells)</dd>
                  <dt>Asset assessment</dt>
                  <dd className="fl-missing-val">
                    {reg.asset_assessment_complete ? 'Complete' : 'Regional asset assessment incomplete'}
                  </dd>
                </dl>
                {Array.isArray(reg.supporting_evidence) && reg.supporting_evidence.length > 0 && (
                  <div className="fl-muted-inline" style={{ marginTop: 4 }}>
                    {reg.supporting_evidence.join(' ')}
                  </div>
                )}
              </div>
            ))}
          </>
        )}
      </section>
    </>
  )
}
