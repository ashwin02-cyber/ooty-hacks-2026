import { useState } from 'react'
import {
  CELL_METERS,
  DEMO_RESPONSE_UNITS,
  FIRE_STATE_LABELS,
  GRID_SIZE,
  MAP_CENTER,
  SECTOR_KM,
  cellToLatLng,
} from '../data/demoWildfireData'
import WildfireMapCanvas from './WildfireMapCanvas'
import SchematicGridCanvas from './SchematicGridCanvas'

const RISK_LABELS = ['Low', 'Moderate', 'High', 'Extreme']

export default function TacticalMapView({
  riskMatrix,
  simData,
  timestep,
  simStatus,
  isLiveMode = false,
  liveMeta = null,
  liveError = null,
  simActionPending = false,
  liveUnits = [],
  liveStations = [],
  onTogglePlay,
  onStepForward,
  onResetSim,
  onSetTimestep,
}) {
  const [layers, setLayers] = useState({
    gridLines: true,
    fireCells: true,
    riskZones: true,
    predictedSpread: true,
    responseUnits: true,
  })
  const initialCenter = cellToLatLng(25, 29)
  const [selectedCell, setSelectedCell] = useState({
    row: 25,
    col: 29,
    lat: initialCenter[0],
    lng: initialCenter[1],
  })
  const [hoverCoord, setHoverCoord] = useState({
    lat: MAP_CENTER[0],
    lng: MAP_CENTER[1],
  })

  const toggleLayer = (key) => {
    setLayers((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  const metrics = simData?.metrics ?? {
    activeCells: 0,
    burnedCells: 0,
    containedCells: 0,
    predictedCells: 0,
    areaHectares: 0,
    containmentPct: 0,
  }
  const useSchematic = isLiveMode && !liveMeta?.hasGeographicOrigin
  const maxStep = isLiveMode ? 144 : 24
  const selectedIdx = selectedCell.row * GRID_SIZE + selectedCell.col
  const selectedRisk = riskMatrix?.[selectedIdx] ?? 0
  const selectedState = simData?.state?.[selectedIdx] ?? 0
  const selectedContained = Boolean(simData?.containmentMask?.[selectedIdx])
  const selectedProb = Math.round((simData?.spreadProb?.[selectedIdx] ?? 0) * 100)
  const centerCoord = cellToLatLng(selectedCell.row, selectedCell.col)

  return (
    <div className="tactical-split">
      <aside className="gis-rail">
        <section className="gis-section">
          <div className="gis-head">
            <h2>Layers &amp; legend</h2>
            <span>64×64 · 100 m</span>
          </div>

          <label className="layer-row">
            <span className="layer-row-left">
              <input
                type="checkbox"
                checked={layers.gridLines}
                onChange={() => toggleLayer('gridLines')}
              />
              <span className="swatch" style={{ background: 'transparent', border: '1px solid #98a19d' }} />
              <span>100 m grid</span>
            </span>
            <span style={{ fontSize: 12, color: '#98a19d' }}>4,096</span>
          </label>

          <label className="layer-row">
            <span className="layer-row-left">
              <input
                type="checkbox"
                checked={layers.fireCells}
                onChange={() => toggleLayer('fireCells')}
              />
              <span className="swatch" style={{ background: '#c4372d' }} />
              <span>Fire &amp; containment</span>
            </span>
            <span style={{ fontSize: 12, color: '#98a19d' }}>
              {metrics.activeCells + metrics.burnedCells + metrics.containedCells}
            </span>
          </label>

          {layers.fireCells && (
            <div className="layer-sublegend">
              <div className="layer-subrow">
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <span className="swatch" style={{ background: '#c4372d' }} /> Active front
                </span>
                <span>{metrics.activeCells}</span>
              </div>
              <div className="layer-subrow">
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <span className="swatch" style={{ background: '#3b3735', border: '1px solid #6e6765' }} /> Burned
                </span>
                <span>{metrics.burnedCells}</span>
              </div>
              <div className="layer-subrow">
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <span className="swatch" style={{ background: '#27734f' }} /> Contained
                </span>
                <span>{metrics.containedCells}</span>
              </div>
            </div>
          )}

          <label className="layer-row">
            <span className="layer-row-left">
              <input
                type="checkbox"
                checked={layers.predictedSpread}
                onChange={() => toggleLayer('predictedSpread')}
              />
              <span
                className="swatch"
                style={{
                  background: 'repeating-linear-gradient(135deg, rgba(184,110,24,0.45), rgba(184,110,24,0.45) 2px, transparent 2px, transparent 4px)',
                  border: '1px solid #d4882a',
                }}
              />
              <span>Predicted spread</span>
            </span>
            <span style={{ fontSize: 12, color: '#98a19d' }}>
              {metrics.predictedCells}
            </span>
          </label>

          <label className="layer-row">
            <span className="layer-row-left">
              <input
                type="checkbox"
                checked={layers.riskZones}
                onChange={() => toggleLayer('riskZones')}
              />
              <span className="swatch" style={{ background: 'rgba(196,55,45,0.28)', border: '1px solid rgba(184,110,24,0.55)' }} />
              <span>Terrain risk zones</span>
            </span>
          </label>

          <label className="layer-row">
            <span className="layer-row-left">
              <input
                type="checkbox"
                checked={layers.responseUnits}
                onChange={() => toggleLayer('responseUnits')}
              />
              <span className="swatch" style={{ background: '#379367', borderRadius: '50%' }} />
              <span>Response units</span>
            </span>
            <span style={{ fontSize: 12, color: '#98a19d' }}>
              {isLiveMode ? liveUnits.length : DEMO_RESPONSE_UNITS.length}
            </span>
          </label>
        </section>

        <section className="gis-section">
          <div className="gis-head">
            <h2>Cell inspection</h2>
            <span className="coord" style={{ color: '#e69d45' }}>
              R{String(selectedCell.row).padStart(2, '0')}:C{String(selectedCell.col).padStart(2, '0')}
            </span>
          </div>

          <dl className="kv-grid">
            <dt>Resolution</dt>
            <dd>{CELL_METERS} m × {CELL_METERS} m</dd>
            <dt>Fire state (actual)</dt>
            <dd>{FIRE_STATE_LABELS[selectedState] || 'Unburned'}</dd>
            <dt>Containment line</dt>
            <dd>{selectedContained ? 'Held (fireline)' : 'None'}</dd>
            <dt>Terrain risk</dt>
            <dd>{RISK_LABELS[selectedRisk]}</dd>
            <dt>Spread prob (T+1)</dt>
            <dd>
              {selectedState === 1 || selectedState === 2
                ? 'N/A (burning/burned)'
                : selectedState === 3
                  ? '0% (non-fuel)'
                  : selectedContained
                    ? '0% (contained line)'
                    : `${selectedProb}%`}
            </dd>
            <dt>Coordinates</dt>
            <dd className="coord" style={{ fontSize: 12 }}>
              {useSchematic
                ? 'Grid only (no CRS/origin)'
                : `${centerCoord[0].toFixed(4)}, ${centerCoord[1].toFixed(4)}`}
            </dd>
            <dt>Containment</dt>
            <dd>
              {metrics.containmentPct}% ({metrics.containedCells} /{' '}
              {metrics.containmentDenominator ?? (metrics.containedCells + metrics.activeCells)} perimeter)
            </dd>
          </dl>
        </section>

        <section className="gis-section">
          <div className="gis-head">
            <h2>Data provenance</h2>
            <span>{isLiveMode ? 'Live synthetic' : 'Non-live'}</span>
          </div>
          {liveError && (
            <div className="fl-error-banner" role="alert" style={{ marginBottom: 8 }}>
              {liveError}
            </div>
          )}
          <p style={{ margin: 0, fontSize: 13, color: '#98a19d', lineHeight: 1.5 }}>
            {isLiveMode
              ? `Live backend simulation (${liveMeta?.simulationId || ''}). Prediction source: ${liveMeta?.predictionSource || 'simulation_engine_estimate'}. Rendered schematically without real-world CRS/origin.`
              : 'Illustrative forest demonstration scenario in the Mudumalai region. Exact reserve-boundary containment has not been independently verified. No real wildfire is represented.'}
          </p>
        </section>
      </aside>

      <div className="map-column">
        <div className="map-stage">
          <div className="leaflet-full">
            {useSchematic ? (
              <SchematicGridCanvas
                riskMatrix={riskMatrix}
                simData={simData}
                layers={layers}
                selectedCell={selectedCell}
                onSelectCell={setSelectedCell}
                onHoverCell={(cell) =>
                  setHoverCoord({ lat: null, lng: null, row: cell.row, col: cell.col })
                }
                units={liveUnits}
                stations={liveStations}
              />
            ) : (
              <WildfireMapCanvas
                riskMatrix={riskMatrix}
                simData={simData}
                layers={layers}
                selectedCell={selectedCell}
                onSelectCell={setSelectedCell}
                onHoverCoord={setHoverCoord}
                zoom={13}
                units={isLiveMode ? liveUnits : DEMO_RESPONSE_UNITS}
              />
            )}
          </div>

          <div className="map-overlay-legend coord">
            <span>{SECTOR_KM}×{SECTOR_KM} km</span>
            <span>·</span>
            <span>
              {useSchematic
                ? hoverCoord.row !== undefined
                  ? `Schematic R${String(hoverCoord.row).padStart(2, '0')}:C${String(hoverCoord.col).padStart(2, '0')}`
                  : 'Schematic 64×64 (no CRS)'
                : `${hoverCoord.lat.toFixed(4)}° N, ${hoverCoord.lng.toFixed(4)}° E`}
            </span>
            <span>·</span>
            <span>Click cell to inspect</span>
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
    </div>
  )
}
