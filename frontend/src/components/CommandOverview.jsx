import { useState } from 'react'
import {
  DEMO_FIRE_ZONES,
  DEMO_RESPONSE_UNITS,
  cellToLatLng,
} from '../data/demoWildfireData'
import WildfireMapCanvas from './WildfireMapCanvas'
import SchematicGridCanvas from './SchematicGridCanvas'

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
  isLiveMode = false,
  liveMeta = null,
  liveSimStatus = null,
  liveUnits = [],
  liveBackendImpact = null,
  liveError = null,
  simActionPending = false,
  onStartLiveSim,
  onSwitchToDemo,
  onTogglePlay,
  onStepForward,
  onResetSim,
  onSetTimestep,
  onOpenMap,
}) {
  const [selectedSectorId, setSelectedSectorId] = useState('SEC-01')
  const [focusTarget, setFocusTarget] = useState(null)

  const useSchematic = isLiveMode && !liveMeta?.hasGeographicOrigin
  const maxStep = isLiveMode ? 144 : 24

  const metrics = simData?.metrics ?? {
    activeCells: 0,
    burnedCells: 0,
    containedCells: 0,
    predictedCells: 0,
    burnedAreaHectares: 0,
    activeAreaHectares: 0,
    areaHectares: 0,
    containmentPct: 0,
  }
  const burnedOnlyHa =
    typeof metrics.burnedAreaHectares === 'number'
      ? metrics.burnedAreaHectares
      : metrics.burnedCells
  const activeOnlyHa =
    typeof metrics.activeAreaHectares === 'number'
      ? metrics.activeAreaHectares
      : metrics.activeCells

  const sampleCell = isLiveMode ? simData?.cellDetails?.[0] : null
  const liveWeatherLabel =
    sampleCell &&
    typeof sampleCell.wind_speed === 'number' &&
    Number.isFinite(sampleCell.wind_speed) &&
    typeof sampleCell.wind_direction_degrees === 'number' &&
    Number.isFinite(sampleCell.wind_direction_degrees)
      ? `Backend wind: ${sampleCell.wind_speed} m/s @ ${sampleCell.wind_direction_degrees}° (cell 0,0)`
      : 'Weather unavailable'

  const demoSectors = Array.isArray(DEMO_FIRE_ZONES) ? DEMO_FIRE_ZONES : []
  const demoUnits = Array.isArray(DEMO_RESPONSE_UNITS) ? DEMO_RESPONSE_UNITS : []
  const liveZones = Array.isArray(liveBackendImpact?.all_regions)
    ? liveBackendImpact.all_regions
    : []
  const activeLiveUnits = Array.isArray(liveUnits) ? liveUnits : []

  const deployedCount = isLiveMode
    ? activeLiveUnits.filter((u) => u.status === 'deployed').length
    : demoUnits.filter((u) => u.status !== 'STAGING').length
  const totalPersonnel = demoUnits.reduce((acc, u) => acc + u.crew, 0)

  const handleSelectSector = (zone) => {
    setSelectedSectorId(zone.id)
    setFocusTarget(cellToLatLng(zone.centerCell[0], zone.centerCell[1]))
  }

  return (
    <div className="overview-split">
      <div className="map-column">
        <div className="map-stage">
          <div className="leaflet-full">
            {useSchematic ? (
              <SchematicGridCanvas
                riskMatrix={riskMatrix}
                simData={simData}
                layers={OVERVIEW_LAYERS}
              />
            ) : (
              <WildfireMapCanvas
                riskMatrix={riskMatrix}
                simData={simData}
                layers={OVERVIEW_LAYERS}
                focusTarget={focusTarget}
                zoom={13}
              />
            )}
          </div>

          <div className="map-overlay-legend">
            {useSchematic && (
              <span className="coord" style={{ color: '#e69d45' }}>
                Schematic 64×64 · No CRS/origin
              </span>
            )}
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <span className="swatch" style={{ background: '#c4372d' }} /> Burning
            </span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <span className="swatch" style={{ background: '#3b3735' }} /> Burned
            </span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <span className="swatch" style={{ background: '#c77c1e' }} />
              {isLiveMode ? 'Engine spread est.' : 'Predicted spread'}
            </span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <span className="swatch" style={{ background: '#27734f' }} /> Suppressed
            </span>
            <button className="text-link" onClick={onOpenMap}>
              Open Tactical Map →
            </button>
          </div>
        </div>

        <div className="map-transport" aria-label="Simulation controls">
          <div className="map-transport-left">
            <button
              className="fl-btn primary"
              onClick={onTogglePlay}
              disabled={simActionPending || (isLiveMode && simStatus === 'Complete')}
            >
              {simStatus === 'Running' ? 'Pause' : 'Run'}
            </button>
            <button
              className="fl-btn"
              onClick={onStepForward}
              disabled={simActionPending || timestep >= maxStep || (isLiveMode && simStatus === 'Complete')}
            >
              Step
            </button>
            <button
              className="fl-btn"
              onClick={onResetSim}
              disabled={simActionPending}
            >
              Reset
            </button>
          </div>

          <div className="map-transport-scrubber">
            <span className="coord" style={{ whiteSpace: 'nowrap' }}>
              T+{String(timestep).padStart(2, '0')} ({timestep * 10} min)
            </span>
            <input
              type="range"
              min={0}
              max={maxStep}
              value={Math.min(maxStep, timestep)}
              disabled={isLiveMode}
              onChange={(e) => onSetTimestep(Number(e.target.value))}
              aria-label="Simulation timestep"
            />
            <span style={{ color: '#98a19d', whiteSpace: 'nowrap' }}>
              {simStatus}
            </span>
          </div>

          <span style={{ color: '#98a19d', whiteSpace: 'nowrap' }}>
            {isLiveMode
              ? `10 min/step · Live backend (${liveMeta?.dataSource || 'synthetic_demo'})`
              : '10 min/step · Demonstration data'}
          </span>
        </div>
      </div>

      <aside className="incident-sheet">
        {/* A. Incident Identification & Scenario Status */}
        <header className="incident-header-band">
          <div className="incident-title-line">
            <h1>{isLiveMode ? liveSimStatus?.scenario_name || 'Live Simulation' : 'Mudumalai-Region Forest Demonstration Scenario'}</h1>
            <span className="incident-risk-label">{isLiveMode ? 'Live Synthetic' : 'High Risk'}</span>
          </div>
          {liveError && (
            <div className="fl-error-banner" role="alert">
              <div>{liveError}</div>
              <div style={{ display: 'flex', gap: 8, marginTop: 6 }}>
                {onStartLiveSim && (
                  <button type="button" className="fl-btn" onClick={onStartLiveSim}>
                    New Live Sim
                  </button>
                )}
                {isLiveMode && onSwitchToDemo && (
                  <button type="button" className="fl-btn" onClick={onSwitchToDemo}>
                    Use Demo Mode
                  </button>
                )}
              </div>
            </div>
          )}
          <dl className="incident-meta-grid">
            <dt>Weather</dt>
            <dd>{isLiveMode ? liveWeatherLabel : '31 km/h ENE · RH 26% (Demo)'}</dd>
            <dt>Grid</dt>
            <dd>64 × 64 cells · 100 m resolution</dd>
            <dt>Data source</dt>
            <dd>
              {isLiveMode
                ? `Live backend · ${liveMeta?.dataSource || 'synthetic_demo'} (non-geographic)`
                : 'Illustrative forest demonstration scenario in the Mudumalai region. Exact reserve-boundary containment has not been independently verified. No real wildfire is represented.'}
            </dd>
          </dl>
        </header>

        {/* B. Situation Assessment */}
        <section className="sheet-section">
          <div className="sheet-section-head">
            <h2>Situation assessment</h2>
            <span>{isLiveMode ? `Live engine · T+${String(timestep).padStart(2, '0')}` : `Demo model · T+${String(timestep).padStart(2, '0')}`}</span>
          </div>

          <div className="situation-lead">
            <span className="situation-area">
              {metrics.areaHectares} ha (burned + active burning)
            </span>
            <span
              className="situation-contain"
              title="Containment = contained cells / (contained + active fire front cells)"
            >
              {metrics.containmentPct}% contained
            </span>
          </div>

          <div className="contain-track">
            <div
              className="contain-fill"
              style={{ width: `${metrics.containmentPct}%` }}
            />
          </div>

          <div className="situation-kv">
            <div>
              <span className="situation-kv-label">Active burning</span>
              <span className="situation-kv-val" style={{ color: '#c4372d' }}>
                {metrics.activeCells} cells · {activeOnlyHa} ha
              </span>
            </div>
            <div>
              <span className="situation-kv-label">Burned only</span>
              <span className="situation-kv-val">{burnedOnlyHa} ha</span>
            </div>
            <div>
              <span className="situation-kv-label">Predicted spread</span>
              <span className="situation-kv-val" style={{ color: '#b86e18' }}>
                +{metrics.predictedCells} cells
              </span>
            </div>
          </div>
        </section>

        {/* C. Sector Assessment */}
        <section className="sheet-section">
          <div className="sheet-section-head">
            <h2>Sector assessment</h2>
            <span>
              {isLiveMode
                ? 'Backend regional impact zones'
                : 'Demo reference · Click row to focus'}
            </span>
          </div>

          {isLiveMode ? (
            <table className="ops-table">
              <thead>
                <tr>
                  <th>Region</th>
                  <th>Status</th>
                  <th>Burning / Burned</th>
                  <th style={{ textAlign: 'right' }}>Threatened</th>
                </tr>
              </thead>
              <tbody>
                {liveZones.map((zone) => (
                  <tr key={zone.region_id}>
                    <td className="cell-title">
                      {zone.name}{' '}
                      <span className="coord fl-muted-inline">({zone.region_id})</span>
                      {zone.is_demo_metadata && (
                        <div className="fl-muted-inline">Unverified demo metadata</div>
                      )}
                    </td>
                    <td className="coord" style={{ whiteSpace: 'nowrap' }}>
                      {zone.classification}
                    </td>
                    <td className="coord" style={{ whiteSpace: 'nowrap' }}>
                      {zone.burning_cells} / {zone.burned_cells}
                    </td>
                    <td className="coord" style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                      {zone.predicted_threat_cells}
                    </td>
                  </tr>
                ))}
                {liveZones.length === 0 && (
                  <tr>
                    <td colSpan={4} className="empty-state-note">
                      No live regional zone assessment available.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          ) : (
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
                {demoSectors.map((zone) => {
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
                {demoSectors.length === 0 && (
                  <tr>
                    <td colSpan={4} className="empty-state-note">
                      No active sector data available.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          )}
        </section>

        {/* D. Resource Deployment */}
        <section className="sheet-section">
          <div className="sheet-section-head">
            <h2>Resource deployment</h2>
            <span>
              {isLiveMode
                ? `${deployedCount}/${activeLiveUnits.length} deployed (live)`
                : `${deployedCount}/${demoUnits.length} active · ${totalPersonnel} crew (demo)`}
            </span>
          </div>

          {isLiveMode ? (
            <table className="ops-table">
              <thead>
                <tr>
                  <th>Unit</th>
                  <th>Assignment</th>
                  <th>Status</th>
                  <th style={{ textAlign: 'right' }}>Station</th>
                </tr>
              </thead>
              <tbody>
                {activeLiveUnits.map((unit) => (
                  <tr key={unit.unit_id}>
                    <td className="cell-title coord" style={{ whiteSpace: 'nowrap' }}>
                      {unit.callsign} ({unit.unit_id})
                    </td>
                    <td className="coord">
                      {unit.assignment
                        ? `R${unit.assignment.target_row}:C${unit.assignment.target_col}`
                        : 'Unassigned'}
                    </td>
                    <td className="coord" style={{ whiteSpace: 'nowrap' }}>
                      {unit.status}
                    </td>
                    <td className="coord" style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                      {unit.station_id || 'Unassigned'}
                    </td>
                  </tr>
                ))}
                {activeLiveUnits.length === 0 && (
                  <tr>
                    <td colSpan={4} className="empty-state-note">
                      No live response units registered for this simulation.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          ) : (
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
                {demoUnits.map((unit) => {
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
                {demoUnits.length === 0 && (
                  <tr>
                    <td colSpan={4} className="empty-state-note">
                      No response units currently assigned.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          )}
        </section>
      </aside>
    </div>
  )
}
