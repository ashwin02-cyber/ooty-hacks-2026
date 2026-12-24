import { useState } from 'react'
import { predictWildfireIntensity } from '../api/metrics'

const REGIONS = [
  'South_Asia',
  'South_America',
  'Southeast_Asia',
  'Sub_Saharan_Africa',
  'Mediterranean',
  'North_America',
  'Australia',
]

function suggestUnits(intensity, riskScore) {
  if (intensity === 'Extreme' || riskScore >= 0.72) return '4–6 units (aerial + ground + tanker)'
  if (intensity === 'High' || riskScore >= 0.58) return '3–4 units (ground + tanker)'
  if (intensity === 'Moderate' || riskScore >= 0.42) return '2 units (ground crew)'
  return '1 unit (patrol / monitoring)'
}

function projectSpreadAreaHa(riskScore, windKmh, hours) {
  // Explicit heuristic projection from model risk score & wind speed (NOT confirmed burned area)
  const windFactor = 1 + Math.max(0, windKmh) / 40
  const baseHaPerHour = Math.max(0.4, riskScore * 4.5)
  return Number((baseHaPerHour * windFactor * hours).toFixed(1))
}

export default function ScenarioRiskPanel({ onPredictionRecorded }) {
  const [form, setForm] = useState({
    temp_max_c: 36,
    humidity_pct: 22,
    wind_max_kmh: 28,
    wind_direction_deg: 80,
    brightness_k: 348,
    precip_mm: 0,
    month: 3,
    region: 'South_Asia',
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)

  const handleChange = (field) => (event) => {
    const val = field === 'region' ? event.target.value : Number(event.target.value)
    setForm((prev) => ({ ...prev, [field]: val }))
  }

  const handleRun = async (event) => {
    event.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const res = await predictWildfireIntensity({
        temp_max_c: form.temp_max_c,
        humidity_pct: form.humidity_pct,
        wind_max_kmh: form.wind_max_kmh,
        precip_mm: form.precip_mm,
        brightness_k: form.brightness_k,
        month: form.month,
        region: form.region,
      })
      const data = res?.data || res
      setResult(data)
      if (onPredictionRecorded) {
        onPredictionRecorded({
          timestamp: new Date().toISOString(),
          ...form,
          ...data,
        })
      }
    } catch (err) {
      setResult(null)
      setError(err?.message || 'Risk prediction failed. Backend model endpoint unavailable.')
    } finally {
      setLoading(false)
    }
  }

  const spreadForecast = result
    ? [
        { horizon: '1-hour', areaHa: projectSpreadAreaHa(result.risk_score, form.wind_max_kmh, 1) },
        { horizon: '3-hour', areaHa: projectSpreadAreaHa(result.risk_score, form.wind_max_kmh, 3) },
        { horizon: '6-hour', areaHa: projectSpreadAreaHa(result.risk_score, form.wind_max_kmh, 6) },
      ]
    : []

  return (
    <section style={{ marginTop: 18 }}>
      <div className="log-header">
        <div>
          <h3 style={{ margin: 0, fontSize: 18, fontWeight: 600 }}>
            Scenario Risk Prediction &amp; Spread Forecast
          </h3>
          <p style={{ margin: '4px 0 0', fontSize: 13, color: '#58605c' }}>
            Invokes live backend <code>POST /api/models/predict-intensity</code> (never substitutes mock predictions)
          </p>
        </div>
      </div>

      <form className="fl-dispatch-form" onSubmit={handleRun}>
        <label className="fl-form-field">
          Temperature (°C)
          <input
            type="number"
            step="0.5"
            min="-20"
            max="55"
            value={form.temp_max_c}
            onChange={handleChange('temp_max_c')}
            className="fl-select-inline coord"
            aria-label="Temperature (°C)"
          />
        </label>
        <label className="fl-form-field">
          Humidity (%)
          <input
            type="number"
            step="1"
            min="1"
            max="100"
            value={form.humidity_pct}
            onChange={handleChange('humidity_pct')}
            className="fl-select-inline coord"
            aria-label="Humidity (%)"
          />
        </label>
        <label className="fl-form-field">
          Wind Speed (km/h)
          <input
            type="number"
            step="1"
            min="0"
            max="150"
            value={form.wind_max_kmh}
            onChange={handleChange('wind_max_kmh')}
            className="fl-select-inline coord"
            aria-label="Wind Speed (km/h)"
          />
        </label>
        <label className="fl-form-field">
          Wind Direction (°)
          <input
            type="number"
            step="5"
            min="0"
            max="360"
            value={form.wind_direction_deg}
            onChange={handleChange('wind_direction_deg')}
            className="fl-select-inline coord"
            aria-label="Wind Direction (°)"
          />
        </label>
        <label className="fl-form-field">
          Brightness (K)
          <input
            type="number"
            step="1"
            min="280"
            max="450"
            value={form.brightness_k}
            onChange={handleChange('brightness_k')}
            className="fl-select-inline coord"
            aria-label="Brightness (K)"
          />
        </label>
        <label className="fl-form-field">
          Region
          <select
            value={form.region}
            onChange={handleChange('region')}
            className="fl-select-inline"
            aria-label="Region"
          >
            {REGIONS.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" className="fl-btn primary" disabled={loading}>
          {loading ? 'Predicting…' : 'Run Risk Prediction'}
        </button>
      </form>

      {error && (
        <div className="fl-error-banner" role="alert">
          {error}
        </div>
      )}

      {result && (
        <div style={{ marginTop: 10 }}>
          <dl className="kv-grid">
            <dt>Predicted intensity</dt>
            <dd className="coord">{result.predicted_intensity}</dd>
            <dt>Highest risk score</dt>
            <dd className="coord">{Number(result.risk_score).toFixed(4)} (0–1 scale)</dd>
            <dt>Suggested response units</dt>
            <dd>{suggestUnits(result.predicted_intensity, result.risk_score)}</dd>
            <dt>Model / latency</dt>
            <dd className="coord">
              v{result.model_version} · {result.model_name} · {result.inference_ms} ms
            </dd>
          </dl>

          <div style={{ width: '100%', overflowX: 'auto', marginTop: 10 }}>
            <table className="ops-table">
              <thead>
                <tr>
                  <th>Forecast Horizon</th>
                  <th>Projected Spread Area (est.)</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {spreadForecast.map((row) => (
                  <tr key={row.horizon}>
                    <td className="coord">{row.horizon}</td>
                    <td className="coord">{row.areaHa} ha</td>
                    <td>Predicted spread (not confirmed burned area)</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  )
}
