import { useState } from 'react'
import {
  CELL_METERS,
  GRID_SIZE,
  MAP_CENTER,
  SECTOR_KM,
  cellToLatLng,
} from '../data/demoWildfireData'
import WildfireMapCanvas from './WildfireMapCanvas'

const RISK_LABELS = ['Low', 'Moderate', 'High', 'Extreme']
const STATE_LABELS = ['Unburned', 'Active fire', 'Burned / smoldering', 'Contained line', 'Predicted spread']

export default function TacticalMapView({
  riskMatrix,
  simData,
  timestep,
  simStatus,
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
  const [selectedCell, setSelectedCell] = useState({
    row: 25,
    col: 29,
    lat: MAP_CENTER[0],
    lng: MAP_CENTER[1],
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
  const selectedIdx = selectedCell.row * GRID_SIZE + selectedCell.col
  const selectedRisk = riskMatrix?.[selectedIdx] ?? 0
  const selectedState = simData?.state?.[selectedIdx] ?? 0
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
              {metrics.activeCells + metrics.burnedCells}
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
            <span style={{ fontSize: 12, color: '#98a19d' }}>6</span>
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
            <dt>Fire state</dt>
            <dd>{STATE_LABELS[selectedState]}</dd>
            <dt>Terrain risk</dt>
            <dd>{RISK_LABELS[selectedRisk]}</dd>
            <dt>Spread prob (T+1)</dt>
            <dd>{selectedState === 1 || selectedState === 2 ? '100%' : `${selectedProb}%`}</dd>
            <dt>Coordinates</dt>
            <dd className="coord" style={{ fontSize: 12 }}>
              {centerCoord[0].toFixed(4)}, {centerCoord[1].toFixed(4)}
            </dd>
            <dt>Containment</dt>
            <dd>{metrics.containmentPct}% ({metrics.containedCells} cells)</dd>
          </dl>
        </section>

        <section className="gis-section">
          <div className="gis-head">
            <h2>Data provenance</h2>
            <span>Non-live</span>
          </div>
          <p style={{ margin: 0, fontSize: 13, color: '#98a19d', lineHeight: 1.5 }}>
            Client-side demonstration scenario for Nilgiris Ridge. Live backend simulation is not yet connected.
          </p>
        </section>
      </aside>

      <div className="map-column">
        <div className="map-stage">
          <div className="leaflet-full">
            <WildfireMapCanvas
              riskMatrix={riskMatrix}
              simData={simData}
              layers={layers}
              selectedCell={selectedCell}
              onSelectCell={setSelectedCell}
              onHoverCoord={setHoverCoord}
              zoom={13}
            />
          </div>

          <div className="map-overlay-legend coord">
            <span>{SECTOR_KM}×{SECTOR_KM} km</span>
            <span>·</span>
            <span>{hoverCoord.lat.toFixed(4)}° N, {hoverCoord.lng.toFixed(4)}° E</span>
            <span>·</span>
            <span>Click cell to inspect</span>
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
    </div>
  )
}
