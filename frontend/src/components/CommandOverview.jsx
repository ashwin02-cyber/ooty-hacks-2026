import { useState } from 'react'
import {
  DEMO_FIRE_ZONES,
  DEMO_RESPONSE_UNITS,
  cellToLatLng,
} from '../data/demoWildfireData'
import WildfireMapCanvas from './WildfireMapCanvas'

const OVERVIEW_LAYERS = {
  gridLines: false,
  fireCells: true,
  riskZones: true,
  predictedSpread: true,
  responseUnits: true,
}

export default function CommandOverview({
  riskMatrix,
  simData,
  timestep,
  simStatus,
  onTogglePlay,
  onStepForward,
  onResetSim,
  onSetTimestep,
  onOpenMap,
}) {
  const [selectedSectorId, setSelectedSectorId] = useState('SEC-01')
  const [focusTarget, setFocusTarget] = useState(null)

  const metrics = simData?.metrics ?? {
    activeCells: 0,
    burnedCells: 0,
    containedCells: 0,
    predictedCells: 0,
    areaHectares: 0,
    containmentPct: 0,
  }
  const sectors = Array.isArray(DEMO_FIRE_ZONES) ? DEMO_FIRE_ZONES : []
  const units = Array.isArray(DEMO_RESPONSE_UNITS) ? DEMO_RESPONSE_UNITS : []

  const deployedCount = units.filter((u) => u.status !== 'STAGING').length
  const totalPersonnel = units.reduce((acc, u) => acc + u.crew, 0)

  const handleSelectSector = (zone) => {
    setSelectedSectorId(zone.id)
    setFocusTarget(cellToLatLng(zone.centerCell[0], zone.centerCell[1]))
  }

  return (
    <div className="overview-split">
      <div className="map-column">
        <div className="map-stage">
          <div className="leaflet-full">
            <WildfireMapCanvas
              riskMatrix={riskMatrix}
              simData={simData}
              layers={OVERVIEW_LAYERS}
              focusTarget={focusTarget}
              zoom={13}
            />
          </div>

          <div className="map-overlay-legend">
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <span className="swatch" style={{ background: '#c4372d' }} /> Active fire
            </span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <span className="swatch" style={{ background: '#3b3735' }} /> Burned
            </span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <span className="swatch" style={{ background: '#c77c1e' }} /> Predicted spread
            </span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <span className="swatch" style={{ background: '#27734f' }} /> Contained
            </span>
            <button className="text-link" onClick={onOpenMap}>
              Open Tactical Map →
            </button>
          </div>
        </div>

        <div className="map-transport" aria-label="Simulation controls">
          <div className="map-transport-left">
            <button className="fl-btn primary" onClick={onTogglePlay}>
              {simStatus === 'Running' ? 'Pause' : 'Run'}
            </button>
            <button
              className="fl-btn"
              onClick={onStepForward}
              disabled={timestep >= 24}
            >
              Step
            </button>
            <button className="fl-btn" onClick={onResetSim}>
              Reset
            </button>
          </div>

          <div className="map-transport-scrubber">
            <span className="coord" style={{ whiteSpace: 'nowrap' }}>
              T+{String(timestep).padStart(2, '0')}
            </span>
            <input
              type="range"
              min={0}
              max={24}
              value={timestep}
              onChange={(e) => onSetTimestep(Number(e.target.value))}
              aria-label="Simulation timestep"
            />
            <span style={{ color: '#98a19d', whiteSpace: 'nowrap' }}>
              {simStatus}
            </span>
          </div>

          <span style={{ color: '#98a19d', whiteSpace: 'nowrap' }}>
            10 min/step · Demonstration data
          </span>
        </div>
      </div>

      <aside className="incident-sheet">
        {/* A. Incident Identification & Scenario Status */}
        <header className="incident-header-band">
          <div className="incident-title-line">
            <h1>Nilgiris Ridge Sector</h1>
            <span className="incident-risk-label">High Risk</span>
          </div>
          <dl className="incident-meta-grid">
            <dt>Weather</dt>
            <dd>31 km/h ENE · RH 26% (Demo)</dd>
            <dt>Grid</dt>
            <dd>64 × 64 cells · 100 m resolution</dd>
            <dt>Data source</dt>
            <dd>Demonstration scenario (non-live)</dd>
          </dl>
        </header>

        {/* B. Situation Assessment */}
        <section className="sheet-section">
          <div className="sheet-section-head">
            <h2>Situation assessment</h2>
            <span>Demo model · T+{String(timestep).padStart(2, '0')}</span>
          </div>

          <div className="situation-lead">
            <span className="situation-area">{metrics.areaHectares} ha affected</span>
            <span className="situation-contain">{metrics.containmentPct}% contained</span>
          </div>

          <div className="contain-track">
            <div
              className="contain-fill"
              style={{ width: `${metrics.containmentPct}%` }}
            />
          </div>

          <div className="situation-kv">
            <div>
              <span className="situation-kv-label">Active fire cells</span>
              <span className="situation-kv-val" style={{ color: '#c4372d' }}>
                {metrics.activeCells}
              </span>
            </div>
            <div>
              <span className="situation-kv-label">Burned area</span>
              <span className="situation-kv-val">{metrics.burnedCells} ha</span>
            </div>
            <div>
              <span className="situation-kv-label">Predicted spread</span>
              <span className="situation-kv-val" style={{ color: '#b86e18' }}>
                +{metrics.predictedCells} ha
              </span>
            </div>
          </div>
        </section>

        {/* C. Sector Assessment */}
        <section className="sheet-section">
          <div className="sheet-section-head">
            <h2>Sector assessment</h2>
            <span>Click row to focus map</span>
          </div>

          <table className="ops-table">
            <thead>
              <tr>
                <th>Sector</th>
                <th>Spread</th>
                <th>Area</th>
                <th style={{ textAlign: 'right' }}>Containment</th>
              </tr>
            </thead>
            <tbody>
              {sectors.map((zone) => {
                const riskColor =
                  zone.risk === 'Critical'
                    ? '#c4372d'
                    : zone.risk === 'High'
                      ? '#b86e18'
                      : zone.risk === 'Moderate'
                        ? '#7b6f2b'
                        : '#27734f'
                return (
                  <tr
                    key={zone.id}
                    className={`clickable ${selectedSectorId === zone.id ? 'selected' : ''}`}
                    onClick={() => handleSelectSector(zone)}
                  >
                    <td className="cell-title">{zone.name}</td>
                    <td style={{ whiteSpace: 'nowrap' }}>{zone.spreadRate}</td>
                    <td style={{ whiteSpace: 'nowrap' }}>{zone.areaHa} ha</td>
                    <td style={{ textAlign: 'right', color: riskColor, fontWeight: 600, whiteSpace: 'nowrap' }}>
                      {zone.containment}%
                    </td>
                  </tr>
                )
              })}
              {sectors.length === 0 && (
                <tr>
                  <td colSpan={4} className="empty-state-note">
                    No active sector data available.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>

        {/* D. Resource Deployment */}
        <section className="sheet-section">
          <div className="sheet-section-head">
            <h2>Resource deployment</h2>
            <span>
              {deployedCount}/{units.length} active · {totalPersonnel} crew
            </span>
          </div>

          <table className="ops-table">
            <thead>
              <tr>
                <th>Unit</th>
                <th>Assignment</th>
                <th>Status</th>
                <th style={{ textAlign: 'right' }}>Sector</th>
              </tr>
            </thead>
            <tbody>
              {units.map((unit) => {
                const statusColor =
                  unit.status === 'AIRBORNE'
                    ? '#b86e18'
                    : unit.status === 'STAGING'
                      ? '#6c7470'
                      : '#27734f'
                return (
                  <tr key={unit.id}>
                    <td className="cell-title" style={{ whiteSpace: 'nowrap' }}>{unit.callsign}</td>
                    <td>{unit.task}</td>
                    <td style={{ color: statusColor, fontWeight: 500, whiteSpace: 'nowrap' }}>
                      {unit.status === 'AIRBORNE'
                        ? 'Airborne'
                        : unit.status === 'STAGING'
                          ? 'Staging'
                          : 'Deployed'}
                    </td>
                    <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>{unit.sector}</td>
                  </tr>
                )
              })}
              {units.length === 0 && (
                <tr>
                  <td colSpan={4} className="empty-state-note">
                    No response units currently assigned.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </aside>
    </div>
  )
}
