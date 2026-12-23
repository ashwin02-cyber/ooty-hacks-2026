import { useCallback, useEffect, useState } from 'react'
import { getBlackoutDemo, getBlackoutStatus } from '../../api/blackout'
import ProvenanceBanner from '../ProvenanceBanner'

export default function BlackoutView({ backendConnected = false }) {
  const [step, setStep] = useState(4)
  const [status, setStatus] = useState(null)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const loadBlackout = useCallback(async (targetStep) => {
    setLoading(true)
    setError(null)
    try {
      const [stRes, demoRes] = await Promise.all([
        getBlackoutStatus(),
        getBlackoutDemo(targetStep),
      ])
      setStatus(stRes?.data || stRes)
      setResult(demoRes?.data || demoRes)
    } catch (err) {
      setError(err?.message || 'Failed to load BLACKOUT reconstruction from backend')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => {
      loadBlackout(step)
    }, 0)
    return () => clearTimeout(timer)
  }, [step, loadBlackout])

  const summary = result?.reconstruction_summary
  const filter = result?.temporal_filter
  const h30 = result?.forecasts?.horizon_30m
  const h60 = result?.forecasts?.horizon_60m
  const sensors = Array.isArray(result?.sensor_health) ? result.sensor_health : []
  const recs = Array.isArray(result?.containment_recommendations)
    ? result.containment_recommendations
    : []

  return (
    <div className="analytics-wrap">
      <div className="analytics-page">
        <header className="analytics-head">
          <div>
            <h1>THE BLACKOUT — Partial-Observability Reconstruction</h1>
            <p>
              Causal sensor-packet filtering (available_step ≤ current_step), hidden-state
              estimation, uncertainty, distinct 30m/60m forecasts, and containment prioritisation
            </p>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <label style={{ fontSize: 13, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <span>Checkpoint step</span>
              <select
                value={step}
                onChange={(e) => setStep(Number(e.target.value))}
                className="fl-select-inline coord"
                aria-label="BLACKOUT checkpoint step"
              >
                {[0, 1, 2, 3, 4, 5, 6, 7, 8].map((s) => (
                  <option key={s} value={s}>
                    T+{String(s).padStart(2, '0')} ({s * 10} min)
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              className="fl-btn"
              onClick={() => loadBlackout(step)}
              disabled={loading}
            >
              {loading ? 'Loading…' : 'Refresh'}
            </button>
          </div>
        </header>

        <ProvenanceBanner
          isDemonstration={true}
          backendConnected={backendConnected}
          incompleteNotice="Organiser CAL01/BLIND01/BLIND02 datasets are not present locally. Displaying SYNTHETIC_DEMO_BLACKOUT benchmark stream."
        />

        {error && (
          <div className="fl-error-banner" role="alert" style={{ marginTop: 12 }}>
            {error}
          </div>
        )}

        {status && (
          <section className="sheet-section" style={{ marginTop: 14 }}>
            <div className="sheet-section-head">
              <h2>Supplied dataset availability</h2>
              <span>Strict filter: {status.strict_temporal_filter}</span>
            </div>
            <div className="situation-kv">
              {Object.entries(status.supplied_datasets || {}).map(([name, st]) => (
                <div key={name}>
                  <span className="situation-kv-label">{name}</span>
                  <span className="situation-kv-val coord">{st}</span>
                </div>
              ))}
            </div>
          </section>
        )}

        {summary && filter && (
          <section className="sheet-section" style={{ marginTop: 14 }}>
            <div className="sheet-section-head">
              <h2>Hidden-state reconstruction summary</h2>
              <span className="coord">
                {result.dataset_label} · T+{String(result.current_step).padStart(2, '0')}
              </span>
            </div>
            <div className="situation-kv">
              <div>
                <span className="situation-kv-label">Observed / Unobserved</span>
                <span className="situation-kv-val coord">
                  {summary.observed_cells} / {summary.unobserved_cells}
                </span>
              </div>
              <div>
                <span className="situation-kv-label">Confirmed burning</span>
                <span className="situation-kv-val coord" style={{ color: '#c4372d' }}>
                  {summary.confirmed_burning_cells} cells · {summary.confirmed_burning_area_ha} ha
                </span>
              </div>
              <div>
                <span className="situation-kv-label">Estimated burning</span>
                <span className="situation-kv-val coord" style={{ color: '#b86e18' }}>
                  {summary.estimated_burning_cells} cells · {summary.estimated_burning_area_ha} ha
                </span>
              </div>
              <div>
                <span className="situation-kv-label">Conflicting cells</span>
                <span className="situation-kv-val coord">{summary.conflicting_cells}</span>
              </div>
              <div>
                <span className="situation-kv-label">Mean uncertainty</span>
                <span className="situation-kv-val coord">{summary.mean_uncertainty}</span>
              </div>
              <div>
                <span className="situation-kv-label">Future packets blocked</span>
                <span className="situation-kv-val coord">{filter.future_packets_blocked}</span>
              </div>
            </div>
            <p className="fl-muted-inline" style={{ marginTop: 8, fontSize: 12 }}>
              Accepted: {filter.accepted_packets} · Duplicates ignored: {filter.duplicate_packets_ignored} ·
              Implausible rejected: {filter.implausible_packets_rejected} · Invalid coords: {filter.invalid_coordinate_packets}
            </p>
          </section>
        )}

        {h30 && h60 && (
          <section className="analytics-pair" style={{ marginTop: 14 }}>
            <div className="chart-section">
              <h3>30-Minute Forecast (+3 steps)</h3>
              <p>Heuristic newly-affected probability ≥ 0.15</p>
              <div className="situation-lead">
                <span className="situation-area coord">{h30.newly_affected_cells_ge_15pct} cells</span>
                <span className="coord">{h30.newly_affected_area_ha_est} ha est.</span>
              </div>
            </div>
            <div className="chart-section">
              <h3>60-Minute Forecast (+6 steps)</h3>
              <p>Distinct longer-horizon newly-affected probability ≥ 0.15</p>
              <div className="situation-lead">
                <span className="situation-area coord">{h60.newly_affected_cells_ge_15pct} cells</span>
                <span className="coord">{h60.newly_affected_area_ha_est} ha est.</span>
              </div>
            </div>
          </section>
        )}

        <section className="sheet-section" style={{ marginTop: 14 }}>
          <div className="sheet-section-head">
            <h2>Sensor network health</h2>
            <span>{sensors.length} sensors observed</span>
          </div>
          <table className="ops-table">
            <thead>
              <tr>
                <th>Sensor</th>
                <th>Status</th>
                <th>Reliability</th>
                <th>Received</th>
                <th>Delayed</th>
                <th>Dupes</th>
                <th>Implausible</th>
                <th>Conflicts</th>
              </tr>
            </thead>
            <tbody>
              {sensors.map((s) => (
                <tr key={s.sensor_id}>
                  <td className="coord cell-title">{s.sensor_id}</td>
                  <td>{s.status}</td>
                  <td className="coord">{s.reliability_score}</td>
                  <td className="coord">{s.total_packets_received}</td>
                  <td className="coord">{s.delayed_packets}</td>
                  <td className="coord">{s.duplicate_packets_ignored}</td>
                  <td className="coord">{s.implausible_packets}</td>
                  <td className="coord">{s.conflict_events}</td>
                </tr>
              ))}
              {sensors.length === 0 && (
                <tr>
                  <td colSpan={8} className="empty-state-note">
                    No sensor packets available at this checkpoint.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>

        <section className="sheet-section" style={{ marginTop: 14 }}>
          <div className="sheet-section-head">
            <h2>Uncertainty-aware containment recommendations</h2>
            <span>{recs.length} prioritised targets</span>
          </div>
          <table className="ops-table">
            <thead>
              <tr>
                <th>Rank</th>
                <th>Cell</th>
                <th>Unit</th>
                <th>Distance</th>
                <th>Rationale</th>
              </tr>
            </thead>
            <tbody>
              {recs.map((rec) => (
                <tr key={`${rec.row}-${rec.col}`}>
                  <td className="coord">#{rec.priority_rank}</td>
                  <td className="coord">R{String(rec.row).padStart(2, '0')}:C{String(rec.col).padStart(2, '0')}</td>
                  <td className="coord">{rec.recommended_unit_id || 'Unassigned'}</td>
                  <td className="coord">{rec.travel_distance_meters != null ? `${rec.travel_distance_meters} m` : '—'}</td>
                  <td>{rec.reason}</td>
                </tr>
              ))}
              {recs.length === 0 && (
                <tr>
                  <td colSpan={5} className="empty-state-note">
                    No containment recommendations available.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  )
}
