import { useEffect, useState } from 'react'
import { getIntensityModelEvaluation } from '../api/metrics'
import ScenarioRiskPanel from './ScenarioRiskPanel'

function escapeCsvCell(value) {
  const str = value == null ? '' : String(value)
  if (/[",\r\n]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`
  }
  return str
}

function downloadCsv(filename, headers, rows) {
  const lines = [
    headers.map(escapeCsvCell).join(','),
    ...rows.map((row) => headers.map((h) => escapeCsvCell(row[h])).join(',')),
  ]
  const blob = new Blob([lines.join('\r\n')], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts'
import {
  DEMO_INCIDENT_LOG,
  DEMO_RESOURCE_METRICS,
  DEMO_RISK_TRENDS,
  DEMO_SPREAD_HISTORY,
} from '../data/demoWildfireData'
import { formatDemoTimestamp } from '../data/formatTimestamp'
import ProvenanceBanner from './ProvenanceBanner'

const TOOLTIP_STYLE = {
  backgroundColor: '#f3f3ef',
  border: '1px solid #bfc3bc',
  borderRadius: '2px',
  fontSize: '13px',
  color: '#181b19',
}

function IntensityEvaluationSection() {
  const [state, setState] = useState({ loading: true, available: false, data: null, error: null })

  useEffect(() => {
    let active = true
    const timer = setTimeout(async () => {
      try {
        const res = await getIntensityModelEvaluation()
        if (!active) return
        setState({
          loading: false,
          available: Boolean(res?.available && res?.data),
          data: res?.data || null,
          error: null,
        })
      } catch (err) {
        if (!active) return
        setState({
          loading: false,
          available: false,
          data: null,
          error: err?.message || 'Unable to load wildfire intensity model evaluation.',
        })
      }
    }, 0)
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [])

  return (
    <section style={{ marginTop: 18 }}>
      <div className="log-header">
        <div>
          <h3 style={{ margin: 0, fontSize: 18, fontWeight: 600 }}>
            Wildfire Intensity ML Evaluation (Temporal Holdout)
          </h3>
          <p style={{ margin: '4px 0 0', fontSize: 13, color: '#58605c' }}>
            {state.data
              ? `${state.data.split_strategy} · Train: ${state.data.train_rows} · Val: ${state.data.val_rows}${
                  state.data.model_version ? ` · v${state.data.model_version}` : ''
                }${
                  state.data.inference_ms_per_sample != null
                    ? ` · ${Number(state.data.inference_ms_per_sample).toFixed(4)} ms/sample`
                    : ''
                }`
              : 'Read-only evaluation artifact from backend /api/models/intensity-evaluation'}
          </p>
        </div>
        {state.data?.frp_mw_excluded_to_avoid_target_leakage && (
          <span className="coord" style={{ fontSize: 12, color: '#27734f' }}>
            frp_mw excluded (no target leakage)
          </span>
        )}
      </div>

      {state.loading && (
        <div className="empty-state-note">Loading wildfire intensity model evaluation…</div>
      )}

      {!state.loading && state.error && (
        <div className="fl-error-banner" role="alert">
          {state.error}
        </div>
      )}

      {!state.loading && !state.error && !state.available && (
        <div className="empty-state-note">
          Model evaluation artifact unavailable (no metrics fabricated).
        </div>
      )}

      {!state.loading && state.available && state.data && (
        <div style={{ width: '100%', overflowX: 'auto' }}>
          <table className="ops-table">
            <thead>
              <tr>
                <th>Model</th>
                <th>Accuracy</th>
                <th>Macro F1</th>
                <th>Weighted F1</th>
                <th>ROC-AUC</th>
                <th>Low F1</th>
                <th>Extreme F1</th>
              </tr>
            </thead>
            <tbody>
              {(state.data.model_comparison || []).map((row) => {
                const isSelected = row.model_name === state.data.selected_model
                return (
                  <tr key={row.model_name}>
                    <td className="coord">
                      {row.model_name}
                      {isSelected ? ' (selected)' : ''}
                    </td>
                    <td className="coord">{Number(row.val_accuracy).toFixed(4)}</td>
                    <td className="coord">{Number(row.val_macro_f1).toFixed(4)}</td>
                    <td className="coord">{Number(row.val_weighted_f1).toFixed(4)}</td>
                    <td className="coord">
                      {row.val_roc_auc_ovr_macro != null
                        ? Number(row.val_roc_auc_ovr_macro).toFixed(4)
                        : '—'}
                    </td>
                    <td className="coord">
                      {row.per_class?.Low?.f1_score != null
                        ? Number(row.per_class.Low.f1_score).toFixed(4)
                        : '—'}
                    </td>
                    <td className="coord">
                      {row.per_class?.Extreme?.f1_score != null
                        ? Number(row.per_class.Extreme.f1_score).toFixed(4)
                        : '—'}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

export default function HistoryAnalyticsView({
  isLiveMode = false,
  backendConnected = false,
  liveMetrics = null,
  metricsError = null,
  evaluations = [],
  evalLoading = false,
  evalError = null,
  onRunEvaluation,
  onRefreshEvaluations,
}) {
  const [query, setQuery] = useState('')

  const filteredLog = DEMO_INCIDENT_LOG.filter((item) => {
    const q = query.trim().toLowerCase()
    if (!q) return true
    return (
      item.id.toLowerCase().includes(q) ||
      item.sector.toLowerCase().includes(q) ||
      item.event.toLowerCase().includes(q) ||
      item.severity.toLowerCase().includes(q)
    )
  })

  if (isLiveMode) {
    const rawHistory = Array.isArray(liveMetrics?.history) ? liveMetrics.history : []
    const historyRows = rawHistory.map((row, idx) => ({
      step: typeof row?.step === 'number' ? row.step : idx,
      total_burning_cells:
        typeof row?.total_burning_cells === 'number' ? row.total_burning_cells : null,
      total_burned_area_hectares:
        typeof row?.total_burned_area_hectares === 'number'
          ? row.total_burned_area_hectares
          : null,
    }))
    const latestEval = evaluations[0] || null
    const evalChartData = latestEval
      ? [
          {
            metric: 'Burned (ha)',
            baseline: latestEval.baseline?.burned_area_ha ?? 0,
            optimised: latestEval.optimised?.burned_area_ha ?? 0,
          },
          {
            metric: 'Suppressed',
            baseline: latestEval.baseline?.suppressed_cells ?? 0,
            optimised: latestEval.optimised?.suppressed_cells ?? 0,
          },
          {
            metric: 'Peak burning',
            baseline: latestEval.baseline?.peak_burning_cells ?? 0,
            optimised: latestEval.optimised?.peak_burning_cells ?? 0,
          },
        ]
      : []

    return (
      <div className="analytics-wrap">
        <div className="analytics-page">
          <header className="analytics-head">
            <div>
              <h1>History &amp; Operational Analytics</h1>
              <p>
                Live backend simulation metrics history and baseline vs. optimised strategy evaluations.
              </p>
            </div>
            <span style={{ fontSize: 13, color: '#58605c', whiteSpace: 'nowrap' }}>
              Live backend · {liveMetrics?.simulation_id || 'Active session'}
            </span>
          </header>

          <ProvenanceBanner
            isDemonstration={false}
            backendConnected={backendConnected}
            incompleteNotice="Displaying real backend metrics and evaluation runs on synthetic demo terrain."
          />

          {metricsError && (
            <div className="fl-error-banner" role="alert" style={{ marginTop: 10 }}>
              {metricsError}
            </div>
          )}

          <section className="analytics-lead" style={{ marginTop: 14 }}>
            <div className="chart-section">
              <h3>Simulation Metrics History</h3>
              <p>Burning cells and cumulative burned area (ha) recorded per step</p>
              <div style={{ width: '100%', height: 260 }}>
                {historyRows.length > 0 ? (
                  <ResponsiveContainer>
                    <AreaChart data={historyRows} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                      <CartesianGrid stroke="#d6d8d2" strokeDasharray="3 3" />
                      <XAxis dataKey="step" stroke="#58605c" fontSize={12} />
                      <YAxis stroke="#58605c" fontSize={12} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Legend wrapperStyle={{ fontSize: 13 }} />
                      <Area
                        type="monotone"
                        dataKey="total_burning_cells"
                        name="Burning cells"
                        stroke="#c4372d"
                        fill="#c4372d"
                        fillOpacity={0.14}
                        strokeWidth={2}
                      />
                      <Area
                        type="monotone"
                        dataKey="total_burned_area_hectares"
                        name="Burned area (ha)"
                        stroke="#3b3735"
                        fill="#3b3735"
                        fillOpacity={0.14}
                        strokeWidth={2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="empty-state-note">
                    No simulation metrics history recorded yet.
                  </div>
                )}
              </div>
            </div>

            <div className="analytics-takeaway">
              <h3>Current simulation summary</h3>
              {liveMetrics ? (
                <dl className="kv-grid" style={{ marginTop: 8 }}>
                  <dt>Step / Elapsed</dt>
                  <dd className="coord">
                    T+{String(liveMetrics.current_step ?? 0).padStart(2, '0')} ({liveMetrics.elapsed_minutes ?? 0} min)
                  </dd>
                  <dt>Burning / Burned</dt>
                  <dd className="coord">
                    {liveMetrics.total_burning_cells ?? 0} / {liveMetrics.total_burned_cells ?? 0} cells
                  </dd>
                  <dt>Burned area</dt>
                  <dd className="coord">{liveMetrics.total_burned_area_hectares ?? 0} ha</dd>
                  <dt>Suppressed</dt>
                  <dd className="coord">{liveMetrics.suppressed_cells ?? 0} cells</dd>
                  <dt>Containment time</dt>
                  <dd className="coord">
                    {typeof liveMetrics.containment_time_minutes === 'number'
                      ? `${liveMetrics.containment_time_minutes} min`
                      : 'Not yet contained'}
                  </dd>
                  <dt>Resource consumed</dt>
                  <dd className="coord">{liveMetrics.resource_consumed ?? 0}</dd>
                </dl>
              ) : (
                <div className="empty-state-note">Metrics unavailable.</div>
              )}
            </div>
          </section>

          <section style={{ marginTop: 18 }}>
            <div className="log-header">
              <div>
                <h3 style={{ margin: 0, fontSize: 18, fontWeight: 600 }}>
                  Baseline vs. Optimised Evaluations
                </h3>
                <p style={{ margin: '4px 0 0', fontSize: 13, color: '#58605c' }}>
                  Deterministic 64×64 synthetic-terrain strategy comparisons (not live operational predictions)
                </p>
              </div>
              <div style={{ display: 'inline-flex', gap: 8 }}>
                <button
                  type="button"
                  className="fl-btn"
                  disabled={evaluations.length === 0}
                  onClick={() =>
                    downloadCsv(
                      'fireline-evaluations-history.csv',
                      [
                        'evaluation_id',
                        'scenario_name',
                        'steps',
                        'baseline_burned_ha',
                        'optimised_burned_ha',
                        'created_at',
                      ],
                      evaluations.map((ev) => ({
                        evaluation_id: ev.evaluation_id,
                        scenario_name: ev.scenario_name,
                        steps: ev.steps,
                        baseline_burned_ha: ev.baseline?.burned_area_ha ?? '',
                        optimised_burned_ha: ev.optimised?.burned_area_ha ?? '',
                        created_at: ev.created_at,
                      }))
                    )
                  }
                >
                  Download CSV
                </button>
                {onRefreshEvaluations && (
                  <button
                    type="button"
                    className="fl-btn"
                    disabled={evalLoading}
                    onClick={onRefreshEvaluations}
                  >
                    Refresh
                  </button>
                )}
                {onRunEvaluation && (
                  <button
                    type="button"
                    className="fl-btn primary"
                    disabled={evalLoading}
                    onClick={() => onRunEvaluation({ steps: 24, seed: 42 })}
                  >
                    {evalLoading ? 'Running Evaluation…' : 'Run Evaluation'}
                  </button>
                )}
              </div>
            </div>

            {evalError && (
              <div className="fl-error-banner" role="alert">
                {evalError}
              </div>
            )}

            {latestEval?.methodology_note && (
              <div className="fl-incomplete-box" role="note" style={{ marginBottom: 12 }}>
                <strong>Methodology:</strong> {latestEval.methodology_note}
              </div>
            )}

            {evalChartData.length > 0 && (
              <div className="chart-section" style={{ marginBottom: 14 }}>
                <p>Latest evaluation ({latestEval.evaluation_id}) comparison</p>
                <div style={{ width: '100%', height: 220 }}>
                  <ResponsiveContainer>
                    <BarChart data={evalChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                      <CartesianGrid stroke="#d6d8d2" strokeDasharray="3 3" />
                      <XAxis dataKey="metric" stroke="#58605c" fontSize={12} />
                      <YAxis stroke="#58605c" fontSize={12} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Legend wrapperStyle={{ fontSize: 13 }} />
                      <Bar dataKey="baseline" name="Baseline" fill="#9aa39e" radius={[2, 2, 0, 0]} />
                      <Bar dataKey="optimised" name="Optimised" fill="#27734f" radius={[2, 2, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            <div style={{ width: '100%', overflowX: 'auto' }}>
              <table className="ops-table">
                <thead>
                  <tr>
                    <th>Evaluation ID</th>
                    <th>Scenario</th>
                    <th>Steps</th>
                    <th>Baseline Burned</th>
                    <th>Optimised Burned</th>
                    <th style={{ textAlign: 'right' }}>Created</th>
                  </tr>
                </thead>
                <tbody>
                  {evaluations.map((ev) => (
                    <tr key={ev.evaluation_id}>
                      <td className="coord">{ev.evaluation_id}</td>
                      <td>{ev.scenario_name}</td>
                      <td className="coord">{ev.steps}</td>
                      <td className="coord">{ev.baseline?.burned_area_ha ?? '—'} ha</td>
                      <td className="coord">{ev.optimised?.burned_area_ha ?? '—'} ha</td>
                      <td style={{ textAlign: 'right' }} className="coord" title={ev.created_at}>
                        {formatDemoTimestamp(ev.created_at)}
                      </td>
                    </tr>
                  ))}
                  {evaluations.length === 0 && (
                    <tr>
                      <td colSpan={6} className="empty-state-note">
                        No backend evaluations recorded yet. Click Run Evaluation to execute one.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          <IntensityEvaluationSection />

          <ScenarioRiskPanel />
        </div>
      </div>
    )
  }

  return (
    <div className="analytics-wrap">
      <div className="analytics-page">
        <header className="analytics-head">
          <div>
            <h1>History &amp; Operational Analytics</h1>
            <p>
              Spread projections, weather risk trends, and containment performance for the Mudumalai-Region Forest Demonstration Scenario.
            </p>
          </div>
          <span style={{ fontSize: 13, color: '#58605c', whiteSpace: 'nowrap' }}>
            Demonstration dataset · 100 m grid
          </span>
        </header>

        <section className="analytics-lead">
          <div className="chart-section">
            <h3>Baseline vs. Intervention Spread</h3>
            <p>Cumulative burned area in hectares across timesteps T+00 to T+24</p>
            <div style={{ width: '100%', height: 260 }}>
              {DEMO_SPREAD_HISTORY.length > 0 ? (
                <ResponsiveContainer>
                  <AreaChart data={DEMO_SPREAD_HISTORY} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid stroke="#d6d8d2" strokeDasharray="3 3" />
                    <XAxis dataKey="step" stroke="#58605c" fontSize={12} />
                    <YAxis stroke="#58605c" fontSize={12} unit=" ha" />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Legend wrapperStyle={{ fontSize: 13 }} />
                    <Area
                      type="monotone"
                      dataKey="baselineHa"
                      name="Unmitigated baseline (ha)"
                      stroke="#c4372d"
                      fill="#c4372d"
                      fillOpacity={0.12}
                      strokeWidth={2}
                    />
                    <Area
                      type="monotone"
                      dataKey="interventionHa"
                      name="Coordinated intervention (ha)"
                      stroke="#27734f"
                      fill="#27734f"
                      fillOpacity={0.16}
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <div className="empty-state-note">No spread history series available.</div>
              )}
            </div>
          </div>

          <div className="analytics-takeaway">
            <h3>Containment effectiveness</h3>
            <p>
              In this illustrative scenario, establishing mineral-soil firelines along Row 16 and Column 43 with aerial support reduces projected burned area at T+24 from 334 ha to 97 ha.
            </p>
            <div style={{ fontSize: 15, color: '#3b433f' }}>
              <div>Projected area saved: 237 ha</div>
              <div>Peak containment rate: 89% at T+24</div>
            </div>
          </div>
        </section>

        <section className="analytics-pair">
          <div className="chart-section">
            <h3>Fire Risk &amp; Weather Trend</h3>
            <p>Fire Risk Index (0–100), wind speed, and relative humidity</p>
            <div style={{ width: '100%', height: 230 }}>
              {DEMO_RISK_TRENDS.length > 0 ? (
                <ResponsiveContainer>
                  <LineChart data={DEMO_RISK_TRENDS} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid stroke="#d6d8d2" strokeDasharray="3 3" />
                    <XAxis dataKey="time" stroke="#58605c" fontSize={12} />
                    <YAxis stroke="#58605c" fontSize={12} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Legend wrapperStyle={{ fontSize: 13 }} />
                    <Line
                      type="monotone"
                      dataKey="riskIndex"
                      name="Risk index"
                      stroke="#c4372d"
                      strokeWidth={2}
                      dot={{ r: 3 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="windKmh"
                      name="Wind (km/h)"
                      stroke="#b86e18"
                      strokeWidth={2}
                      dot={{ r: 3 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="humidityPct"
                      name="Humidity (%)"
                      stroke="#4e5652"
                      strokeWidth={1.5}
                      strokeDasharray="4 4"
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              ) : (
                <div className="empty-state-note">No risk trend series available.</div>
              )}
            </div>
          </div>

          <div className="chart-section">
            <h3>Resource Allocation</h3>
            <p>Deployed units against total available fleet by category</p>
            <div style={{ width: '100%', height: 230 }}>
              {DEMO_RESOURCE_METRICS.length > 0 ? (
                <ResponsiveContainer>
                  <BarChart data={DEMO_RESOURCE_METRICS} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid stroke="#d6d8d2" strokeDasharray="3 3" />
                    <XAxis dataKey="category" stroke="#58605c" fontSize={12} />
                    <YAxis stroke="#58605c" fontSize={12} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Legend wrapperStyle={{ fontSize: 13 }} />
                    <Bar dataKey="deployed" name="Deployed" fill="#b86e18" radius={[2, 2, 0, 0]} />
                    <Bar dataKey="available" name="Total fleet" fill="#9aa39e" radius={[2, 2, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="empty-state-note">No resource allocation data available.</div>
              )}
            </div>
          </div>
        </section>

        <section>
          <div className="log-header">
            <div>
              <h3 style={{ margin: 0, fontSize: 18, fontWeight: 600 }}>Incident &amp; Simulation Log</h3>
              <p style={{ margin: '4px 0 0', fontSize: 13, color: '#58605c' }}>
                Recorded sector events and spread advisories (demonstration data)
              </p>
            </div>
            <input
              type="text"
              className="filter-input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter by sector, ID, or event..."
              aria-label="Filter incident log"
            />
          </div>

          <div style={{ width: '100%', overflowX: 'auto' }}>
            <table className="ops-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Time</th>
                  <th>Sector</th>
                  <th>Severity</th>
                  <th>Event</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {filteredLog.map((item) => {
                  const sevColor =
                    item.severity === 'CRITICAL'
                      ? '#c4372d'
                      : item.severity === 'HIGH'
                        ? '#b86e18'
                        : item.severity === 'CONTAINED'
                          ? '#27734f'
                          : '#4e5652'
                  return (
                    <tr key={item.id}>
                      <td>{item.id}</td>
                      <td>{item.time}</td>
                      <td>{item.sector}</td>
                      <td style={{ color: sevColor, fontWeight: 600 }}>{item.severity}</td>
                      <td className="cell-title">{item.event}</td>
                      <td>{item.source}</td>
                    </tr>
                  )
                })}
                {filteredLog.length === 0 && (
                  <tr>
                    <td colSpan={6} style={{ textAlign: 'center', color: '#6c7470', padding: 20 }}>
                      No matching incident records.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  )
}
