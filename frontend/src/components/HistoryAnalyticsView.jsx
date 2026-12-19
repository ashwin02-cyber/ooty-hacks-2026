import { useState } from 'react'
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

const TOOLTIP_STYLE = {
  backgroundColor: '#f3f3ef',
  border: '1px solid #bfc3bc',
  borderRadius: '2px',
  fontSize: '13px',
  color: '#181b19',
}

export default function HistoryAnalyticsView() {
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

  return (
    <div className="analytics-wrap">
      <div className="analytics-page">
        <header className="analytics-head">
          <div>
            <h1>History &amp; Operational Analytics</h1>
            <p>
              Spread projections, weather risk trends, and containment performance for the Nilgiris Ridge demonstration scenario.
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
