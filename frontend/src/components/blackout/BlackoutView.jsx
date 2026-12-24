import { useCallback, useEffect, useRef, useState } from 'react'
import { getBlackoutDemo, getBlackoutOfficialRun, getBlackoutStatus } from '../../api/blackout'
import ProvenanceBanner from '../ProvenanceBanner'

const GRID_LAYERS = [
  { key: 'newly_affected_30m', label: '30m New Spread', color: [217, 142, 43] },
  { key: 'newly_affected_60m', label: '60m New Spread', color: [196, 55, 45] },
  { key: 'active_burning', label: 'Active Burning', color: [210, 48, 36] },
  { key: 'cumulative_affected', label: 'Cumulative Affected', color: [92, 74, 68] },
  { key: 'uncertainty', label: 'Uncertainty', color: [47, 107, 168] },
]

function BlackoutProbabilityCanvas({ grids }) {
  const canvasRef = useRef(null)
  const [layer, setLayer] = useState('newly_affected_30m')
  const [selected, setSelected] = useState({ row: 28, col: 28 })

  const activeDef = GRID_LAYERS.find((l) => l.key === layer) || GRID_LAYERS[0]
  const matrix = grids?.[layer]

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || !Array.isArray(matrix)) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    const size = grids.rows || 64
    const cell = canvas.width / size
    ctx.fillStyle = '#1b211f'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    const [cr, cg, cb] = activeDef.color
    for (let r = 0; r < size; r++) {
      const row = matrix[r]
      if (!row) continue
      for (let c = 0; c < size; c++) {
        const v = Math.max(0, Math.min(1, Number(row[c] ?? 0)))
        if (v > 0.01) {
          ctx.fillStyle = `rgba(${cr}, ${cg}, ${cb}, ${0.12 + v * 0.88})`
          ctx.fillRect(c * cell, r * cell, cell, cell)
        }
      }
    }
    if (selected) {
      ctx.strokeStyle = '#ffffff'
      ctx.lineWidth = 1.5
      ctx.strokeRect(selected.col * cell, selected.row * cell, cell, cell)
    }
  }, [matrix, grids, activeDef, selected])

  const handleClick = (e) => {
    const canvas = canvasRef.current
    if (!canvas) return
    const rect = canvas.getBoundingClientRect()
    const size = grids?.rows || 64
    const col = Math.max(0, Math.min(size - 1, Math.floor(((e.clientX - rect.left) / rect.width) * size)))
    const row = Math.max(0, Math.min(size - 1, Math.floor(((e.clientY - rect.top) / rect.height) * size)))
    setSelected({ row, col })
  }

  return (
    <section className="sheet-section" style={{ marginTop: 14 }}>
      <div className="sheet-section-head">
        <h2>Full 64×64 probability grid (4,096 cells · schematic)</h2>
        <span className="coord">{activeDef.label}</span>
      </div>
      <div className="fl-filter-row" role="group" aria-label="BLACKOUT probability layer">
        {GRID_LAYERS.map((l) => (
          <button
            key={l.key}
            type="button"
            className={`fl-filter-chip ${layer === l.key ? 'active' : ''}`}
            onClick={() => setLayer(l.key)}
          >
            {l.label}
          </button>
        ))}
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 18, alignItems: 'flex-start' }}>
        <canvas
          ref={canvasRef}
          width={320}
          height={320}
          onClick={handleClick}
          style={{ border: '1px solid #2f3834', cursor: 'crosshair', maxWidth: '100%' }}
          aria-label={`BLACKOUT 64x64 ${activeDef.label} probability grid`}
        />
        <dl className="kv-grid" style={{ flex: '1 1 260px', margin: 0 }}>
          <dt>Inspected cell</dt>
          <dd className="coord">
            R{String(selected.row).padStart(2, '0')}:C{String(selected.col).padStart(2, '0')}
          </dd>
          <dt>Active burning probability</dt>
          <dd className="coord">{grids?.active_burning?.[selected.row]?.[selected.col]?.toFixed(4) ?? '—'}</dd>
          <dt>Cumulative affected probability</dt>
          <dd className="coord">{grids?.cumulative_affected?.[selected.row]?.[selected.col]?.toFixed(4) ?? '—'}</dd>
          <dt>30-min new-spread probability</dt>
          <dd className="coord">{grids?.newly_affected_30m?.[selected.row]?.[selected.col]?.toFixed(4) ?? '—'}</dd>
          <dt>60-min new-spread probability</dt>
          <dd className="coord">{grids?.newly_affected_60m?.[selected.row]?.[selected.col]?.toFixed(4) ?? '—'}</dd>
          <dt>Cell uncertainty</dt>
          <dd className="coord">{grids?.uncertainty?.[selected.row]?.[selected.col]?.toFixed(4) ?? '—'}</dd>
        </dl>
      </div>
    </section>
  )
}

const OFFICIAL_STEPS = [18, 30, 42, 54, 66]
const SYNTHETIC_STEPS = [0, 1, 2, 3, 4, 5, 6, 7, 8]

export default function BlackoutView({ backendConnected = false }) {
  const [source, setSource] = useState('SYNTHETIC')
  const [step, setStep] = useState(4)
  const [status, setStatus] = useState(null)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const loadBlackout = useCallback(async (targetSource, targetStep) => {
    setLoading(true)
    setError(null)
    try {
      const stRes = await getBlackoutStatus()
      const stData = stRes?.data || stRes
      setStatus(stData)

      if (targetSource !== 'SYNTHETIC' && stData?.official_archive_present) {
        const validStep = OFFICIAL_STEPS.includes(targetStep) ? targetStep : 18
        const offRes = await getBlackoutOfficialRun(targetSource, validStep)
        setResult(offRes?.data || offRes)
      } else {
        const demoRes = await getBlackoutDemo(targetStep)
        setResult(demoRes?.data || demoRes)
      }
    } catch (err) {
      setError(err?.message || 'Failed to load BLACKOUT reconstruction from backend')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => {
      loadBlackout(source, step)
    }, 0)
    return () => clearTimeout(timer)
  }, [source, step, loadBlackout])

  const handleSourceChange = (nextSource) => {
    setSource(nextSource)
    setStep(nextSource === 'SYNTHETIC' ? 4 : 18)
  }

  const isOfficial = Boolean(result?.is_official_dataset)
  const stepOptions = source === 'SYNTHETIC' ? SYNTHETIC_STEPS : OFFICIAL_STEPS
  const calMetrics = result?.calibration_metrics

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
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            {status?.official_archive_present && (
              <label style={{ fontSize: 13, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <span>Dataset</span>
                <select
                  value={source}
                  onChange={(e) => handleSourceChange(e.target.value)}
                  className="fl-select-inline coord"
                  aria-label="BLACKOUT dataset source"
                >
                  <option value="CAL01">OFFICIAL: CAL01 (Calibration)</option>
                  <option value="BLIND01">OFFICIAL: BLIND01 (Blind)</option>
                  <option value="BLIND02">OFFICIAL: BLIND02 (Blind)</option>
                  <option value="SYNTHETIC">SYNTHETIC_DEMO_BLACKOUT</option>
                </select>
              </label>
            )}
            <label style={{ fontSize: 13, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <span>Checkpoint step</span>
              <select
                value={step}
                onChange={(e) => setStep(Number(e.target.value))}
                className="fl-select-inline coord"
                aria-label="BLACKOUT checkpoint step"
              >
                {stepOptions.map((s) => (
                  <option key={s} value={s}>
                    T+{String(s).padStart(2, '0')} ({s * 10} min)
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              className="fl-btn"
              onClick={() => loadBlackout(source, step)}
              disabled={loading}
            >
              {loading ? 'Loading…' : 'Refresh'}
            </button>
          </div>
        </header>

        <ProvenanceBanner
          isDemonstration={!isOfficial}
          backendConnected={backendConnected}
          incompleteNotice={
            isOfficial
              ? `Loaded official ${result.scenario_id} (${result.split} split, SHA-256 ${String(result.archive_sha256 || '').slice(0, 12)}…). Strict available_step ≤ ${result.current_step} causal gate enforced.`
              : status?.official_archive_present
                ? 'Showing SYNTHETIC_DEMO_BLACKOUT stream. Switch Dataset selector above to inspect official CAL01, BLIND01, or BLIND02.'
                : 'Organiser CAL01/BLIND01/BLIND02 datasets are not present locally. Displaying SYNTHETIC_DEMO_BLACKOUT benchmark stream.'
          }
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

        {result?.probability_grids && (
          <BlackoutProbabilityCanvas grids={result.probability_grids} />
        )}

        {calMetrics && (
          <section className="sheet-section" style={{ marginTop: 14 }}>
            <div className="sheet-section-head">
              <h2>Official checkpoint evaluation metrics</h2>
              <span className="coord">{result.scenario_id} · {result.split}</span>
            </div>
            {calMetrics.truth_available ? (
              <table className="ops-table">
                <thead>
                  <tr>
                    <th>Target</th>
                    <th>Brier</th>
                    <th>Log Loss</th>
                    <th>Precision</th>
                    <th>Recall</th>
                    <th>F1</th>
                  </tr>
                </thead>
                <tbody>
                  {['burning_now', 'affected_now', 'new_affected_30m', 'new_affected_60m'].map((t) => (
                    <tr key={t}>
                      <td className="coord">{t}</td>
                      <td className="coord">{calMetrics[t]?.brier_score}</td>
                      <td className="coord">{calMetrics[t]?.log_loss}</td>
                      <td className="coord">{calMetrics[t]?.precision}</td>
                      <td className="coord">{calMetrics[t]?.recall}</td>
                      <td className="coord">{calMetrics[t]?.f1_score}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="fl-muted-inline" style={{ margin: 0, fontSize: 13 }}>
                {calMetrics.reason}
              </p>
            )}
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
