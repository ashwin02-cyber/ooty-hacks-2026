import { useState } from 'react'
import {
  DEMO_FIRE_ZONES,
  DEMO_RESPONSE_UNITS,
  cellToLatLng,
} from '../data/demoWildfireData'
import WildfireMapCanvas from './WildfireMapCanvas'
import SchematicGridCanvas from './SchematicGridCanvas'
import { computeCellAreaHectares } from '../api/adapters'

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
  const [selectedSectorId, setSelectedSectorId] = useState(() =>
    isLiveMode ? null : 'SEC-01'
  )
  const [focusTarget, setFocusTarget] = useState(null)

  const useSchematic = isLiveMode && !liveMeta?.hasGeographicOrigin
  const maxStep = isLiveMode ? 144 : 24

  const metrics = simData?.metrics ?? {
    activeCells: 0,
    burnedCells: 0,
    containedCells: 0,
    predictedCells: 0,
    areaHectares: 0,
    containmentPct: 0,
  }
  const sectors = isLiveMode
    ? Array.isArray(liveBackendImpact?.all_regions)
      ? liveBackendImpact.all_regions
      : []
    : Array.isArray(DEMO_FIRE_ZONES)
      ? DEMO_FIRE_ZONES
      : []
  const units = isLiveMode
    ? Array.isArray(liveUnits)
      ? liveUnits
      : []
    : Array.isArray(DEMO_RESPONSE_UNITS)
      ? DEMO_RESPONSE_UNITS
      : []

  const deployedCount = units.filter((u) => {
    const st = String(u.status || '').toUpperCase()
    return st !== 'STAGING' && st !== 'AVAILABLE'
  }).length
  const totalPersonnel = units.reduce(
    (acc, u) => acc + (u.crew ?? u.personnel_count ?? 0),
    0
  )

  const handleSelectSector = (zone, fallbackId = null) => {
    const id = zone.id || zone.region_id || zone.zone_id || zone.name || fallbackId
    setSelectedSectorId(id)
    if (!useSchematic && Array.isArray(zone.centerCell)) {
      setFocusTarget(cellToLatLng(zone.centerCell[0], zone.centerCell[1]))
    }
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
                units={isLiveMode ? units : DEMO_RESPONSE_UNITS}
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
            <dd>
              {isLiveMode
                ? liveSimStatus?.wind_speed != null
                  ? `Synthetic env (${liveSimStatus.wind_speed} m/s @ ${liveSimStatus.wind_direction_deg ?? '—'}°)`
                  : 'Live synthetic env (telemetry unavailable)'
                : '31 km/h ENE · RH 26% (Demo)'}
            </dd>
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
              {metrics.areaHectares != null
                ? `${metrics.areaHectares} ha affected`
                : 'Area unavailable'}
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
              <span className="situation-kv-label">Active fire</span>
              <span className="situation-kv-val" style={{ color: '#c4372d' }}>
                {metrics.activeAreaHectares != null
                  ? `${metrics.activeCells} cells · ${metrics.activeAreaHectares} ha`
                  : `${metrics.activeCells} cells`}
              </span>
            </div>
            <div>
              <span className="situation-kv-label">Burned area</span>
              <span className="situation-kv-val">
                {metrics.burnedAreaHectares != null
                  ? `${metrics.burnedCells} cells · ${metrics.burnedAreaHectares} ha`
                  : `${metrics.burnedCells} cells`}
              </span>
            </div>
            <div>
              <span className="situation-kv-label">Predicted spread</span>
              <span className="situation-kv-val" style={{ color: '#b86e18' }}>
                {metrics.predictedAreaHectares != null
                  ? `+${metrics.predictedCells} cells · +${metrics.predictedAreaHectares} ha`
                  : `+${metrics.predictedCells} cells`}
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
                ? 'Live backend regional assessment (non-geographic)'
                : 'Static T+24 demo ref · Click row to focus'}
            </span>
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
              {sectors.map((zone, idx) => {
                const zoneId =
                  zone.id || zone.region_id || zone.zone_id || zone.name || `sector-${idx}`
                const zoneName = zone.name || zone.zone_name || zoneId
                const riskLevel = (zone.risk || zone.severity || 'Moderate').toLowerCase()
                const riskColor =
                  riskLevel === 'critical'
                    ? '#c4372d'
                    : riskLevel === 'high'
                      ? '#b86e18'
                      : riskLevel === 'moderate'
                        ? '#7b6f2b'
                        : '#27734f'
                const cellAreaHa = computeCellAreaHectares(
                  metrics.cellSizeMeters ?? liveMeta?.cellSizeMeters ?? null
                )
                const env = zone.consequences?.environmental
                const envAreaHa =
                  typeof env?.active_burning_ha === 'number' &&
                  Number.isFinite(env.active_burning_ha) &&
                  typeof env?.burned_ha === 'number' &&
                  Number.isFinite(env.burned_ha)
                    ? Math.round((env.active_burning_ha + env.burned_ha) * 100) / 100
                    : null
                const areaHa =
                  typeof zone.areaHa === 'number' && Number.isFinite(zone.areaHa)
                    ? zone.areaHa
                    : typeof zone.affected_area_hectares === 'number' &&
                        Number.isFinite(zone.affected_area_hectares)
                      ? zone.affected_area_hectares
                      : envAreaHa !== null
                        ? envAreaHa
                        : cellAreaHa !== null && typeof zone.burning_cells === 'number'
                          ? Math.round(zone.burning_cells * cellAreaHa * 100) / 100
                          : null
                return (
                  <tr
                    key={zoneId}
                    className={`clickable ${selectedSectorId === zoneId ? 'selected' : ''}`}
                    onClick={() => handleSelectSector(zone, zoneId)}
                  >
                    <td className="cell-title">{zoneName}</td>
                    <td style={{ whiteSpace: 'nowrap' }}>
                      {zone.spreadRate ?? (zone.severity ? String(zone.severity).toUpperCase() : '—')}
                    </td>
                    <td style={{ whiteSpace: 'nowrap' }}>
                      {areaHa != null
                        ? `${areaHa} ha`
                        : typeof zone.burning_cells === 'number'
                          ? `${zone.burning_cells} cells`
                          : '—'}
                    </td>
                    <td style={{ textAlign: 'right', color: riskColor, fontWeight: 600, whiteSpace: 'nowrap' }}>
                      {zone.containment != null ? `${zone.containment}%` : '—'}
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
              {isLiveMode ? '' : 'Demo · '}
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
                const unitId = unit.id || unit.unit_id
                const unitName = unit.callsign || unit.unit_name || unitId
                const rawStatus = String(unit.status || '').toUpperCase()
                const statusColor =
                  rawStatus === 'AIRBORNE'
                    ? '#b86e18'
                    : rawStatus === 'STAGING' || rawStatus === 'AVAILABLE'
                      ? '#6c7470'
                      : '#27734f'
                return (
                  <tr key={unitId}>
                    <td className="cell-title" style={{ whiteSpace: 'nowrap' }}>{unitName}</td>
                    <td>{unit.task || unit.unit_type || '—'}</td>
                    <td style={{ color: statusColor, fontWeight: 500, whiteSpace: 'nowrap' }}>
                      {rawStatus === 'AIRBORNE'
                        ? 'Airborne'
                        : rawStatus === 'STAGING'
                          ? 'Staging'
                          : unit.status || 'Deployed'}
                    </td>
                    <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                      {unit.sector || unit.station_id || '—'}
                    </td>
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
