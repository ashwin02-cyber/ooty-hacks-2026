import { useEffect, useMemo, useRef } from 'react'
import { MapContainer, TileLayer, Marker, Popup, Rectangle, CircleMarker, useMap, useMapEvents } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import {
  DEMO_RESPONSE_UNITS,
  GRID_BOUNDS,
  GRID_SIZE,
  MAP_CENTER,
  cellToBounds,
  cellToLatLng,
} from '../data/demoWildfireData'

function createUnitIcon(unit) {
  const isAir = unit.status === 'AIRBORNE'
  const isStaging = unit.status === 'STAGING'
  const accent = isAir ? '#d4882a' : isStaging ? '#8e9892' : '#379367'

  const pos = unit.labelPos || 'right'
  const labelStyle =
    pos === 'top'
      ? 'bottom:8px;left:50%;transform:translateX(-50%);'
      : pos === 'bottom'
        ? 'top:8px;left:50%;transform:translateX(-50%);'
        : pos === 'left'
          ? 'right:8px;top:50%;transform:translateY(-50%);'
          : 'left:8px;top:50%;transform:translateY(-50%);'

  return L.divIcon({
    className: 'fireline-unit-marker',
    html: `<div style="position:relative;width:0;height:0;">
      <span style="
        position:absolute;
        left:0;top:0;
        width:8px;height:8px;
        border-radius:50%;
        background:${accent};
        border:1.5px solid #ffffff;
        transform:translate(-50%,-50%);
      "></span>
      <span style="
        position:absolute;
        ${labelStyle}
        background:#1b1f1e;
        border:1px solid ${accent};
        color:#f3f3ef;
        font-family:'IBM Plex Mono',monospace;
        font-size:9.5px;
        font-weight:500;
        padding:1px 4px;
        border-radius:2px;
        white-space:nowrap;
      ">${unit.id}</span>
    </div>`,
    iconSize: [0, 0],
    iconAnchor: [0, 0],
  })
}

function GridCanvasOverlay({ riskMatrix, simData, layers, selectedCell }) {
  const map = useMap()
  const canvasRef = useRef(null)

  useEffect(() => {
    const pane = map.getPane('overlayPane')
    if (!pane) return

    const canvas = document.createElement('canvas')
    canvas.style.position = 'absolute'
    canvas.style.top = '0'
    canvas.style.left = '0'
    canvas.style.pointerEvents = 'none'
    canvas.style.zIndex = '250'
    pane.appendChild(canvas)
    canvasRef.current = canvas

    const draw = () => {
      const size = map.getSize()
      const topLeft = map.containerPointToLayerPoint([0, 0])
      L.DomUtil.setPosition(canvas, topLeft)

      const dpr = window.devicePixelRatio || 1
      canvas.width = size.x * dpr
      canvas.height = size.y * dpr
      canvas.style.width = `${size.x}px`
      canvas.style.height = `${size.y}px`

      const ctx = canvas.getContext('2d')
      if (!ctx) return
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.clearRect(0, 0, size.x, size.y)

      const nw = map.latLngToContainerPoint([GRID_BOUNDS.north, GRID_BOUNDS.west])
      const se = map.latLngToContainerPoint([GRID_BOUNDS.south, GRID_BOUNDS.east])

      const totalW = se.x - nw.x
      const totalH = se.y - nw.y
      const cellW = totalW / GRID_SIZE
      const cellH = totalH / GRID_SIZE

      const state = simData?.state
      const containmentMask = simData?.containmentMask
      const hasState = Boolean(state && typeof state.length === 'number')
      const hasRisk = Boolean(riskMatrix && typeof riskMatrix.length === 'number')

      for (let r = 0; r < GRID_SIZE; r++) {
        for (let c = 0; c < GRID_SIZE; c++) {
          const idx = r * GRID_SIZE + c
          const x = nw.x + c * cellW
          const y = nw.y + r * cellH

          if (x + cellW < 0 || y + cellH < 0 || x > size.x || y > size.y) continue

          if (layers.riskZones && hasRisk && idx < riskMatrix.length) {
            const rk = riskMatrix[idx] ?? 0
            if (rk === 3) {
              ctx.fillStyle = 'rgba(217, 75, 67, 0.14)'
              ctx.fillRect(x, y, cellW, cellH)
            } else if (rk === 2) {
              ctx.fillStyle = 'rgba(217, 138, 43, 0.10)'
              ctx.fillRect(x, y, cellW, cellH)
            }
          }

          const cellState = hasState && idx < state.length ? (state[idx] ?? 0) : 0
          const isContained = Boolean(containmentMask && idx < containmentMask.length && containmentMask[idx] === 1)

          if (layers.fireCells) {
            if (isContained) {
              // Contained fireline (separate overlay, not a fire_state)
              ctx.fillStyle = 'rgba(39, 115, 79, 0.74)'
              ctx.fillRect(x, y, cellW, cellH)
              if (cellW >= 4) {
                ctx.strokeStyle = 'rgba(29, 89, 61, 0.9)'
                ctx.lineWidth = 0.85
                ctx.strokeRect(x + 0.5, y + 0.5, Math.max(0, cellW - 1), Math.max(0, cellH - 1))
              }
            } else if (cellState === 1) {
              // burning
              ctx.fillStyle = 'rgba(196, 55, 45, 0.78)'
              ctx.fillRect(x, y, cellW, cellH)
              if (cellW >= 4) {
                ctx.strokeStyle = 'rgba(143, 34, 27, 0.9)'
                ctx.lineWidth = 0.8
                ctx.strokeRect(x + 0.5, y + 0.5, Math.max(0, cellW - 1), Math.max(0, cellH - 1))
              }
            } else if (cellState === 2) {
              // burned
              ctx.fillStyle = 'rgba(46, 43, 42, 0.62)'
              ctx.fillRect(x, y, cellW, cellH)
              if (cellW >= 4) {
                ctx.strokeStyle = 'rgba(72, 66, 64, 0.55)'
                ctx.lineWidth = 0.65
                ctx.strokeRect(x + 0.5, y + 0.5, Math.max(0, cellW - 1), Math.max(0, cellH - 1))
              }
            } else if (cellState === 3) {
              // non_fuel
              ctx.fillStyle = 'rgba(120, 128, 124, 0.35)'
              ctx.fillRect(x, y, cellW, cellH)
            }
          }

          if (layers.predictedSpread && cellState === 0 && !isContained && (simData?.spreadProb?.[idx] ?? 0) > 0.28) {
            // Predicted spread: muted amber + diagonal hatch (separate from actual fire_state)
            ctx.fillStyle = 'rgba(184, 110, 24, 0.24)'
            ctx.fillRect(x, y, cellW, cellH)
            if (cellW >= 5) {
              ctx.strokeStyle = 'rgba(184, 110, 24, 0.72)'
              ctx.lineWidth = 0.75
              ctx.beginPath()
              ctx.moveTo(x + 1, y + cellH - 1)
              ctx.lineTo(x + cellW - 1, y + 1)
              ctx.stroke()
            }
            ctx.strokeStyle = 'rgba(184, 110, 24, 0.85)'
            ctx.lineWidth = 0.75
            ctx.strokeRect(x + 0.5, y + 0.5, Math.max(0, cellW - 1), Math.max(0, cellH - 1))
          }
        }
      }

      if (layers.gridLines && cellW >= 2) {
        ctx.strokeStyle = 'rgba(28, 34, 31, 0.22)'
        ctx.lineWidth = 0.65
        ctx.beginPath()
        for (let i = 0; i <= GRID_SIZE; i++) {
          const gx = Math.round(nw.x + i * cellW) + 0.5
          ctx.moveTo(gx, nw.y)
          ctx.lineTo(gx, se.y)
          const gy = Math.round(nw.y + i * cellH) + 0.5
          ctx.moveTo(nw.x, gy)
          ctx.lineTo(se.x, gy)
        }
        ctx.stroke()
      }

      ctx.strokeStyle = 'rgba(27, 31, 30, 0.55)'
      ctx.lineWidth = 1.25
      ctx.strokeRect(nw.x, nw.y, totalW, totalH)

      if (selectedCell) {
        const sx = nw.x + selectedCell.col * cellW
        const sy = nw.y + selectedCell.row * cellH
        ctx.strokeStyle = '#181b19'
        ctx.lineWidth = 2.2
        ctx.strokeRect(sx, sy, cellW, cellH)
        ctx.strokeStyle = '#ffffff'
        ctx.lineWidth = 1.1
        ctx.strokeRect(sx + 1, sy + 1, Math.max(0, cellW - 2), Math.max(0, cellH - 2))
      }
    }

    draw()
    map.on('move zoom viewreset resize', draw)
    return () => {
      map.off('move zoom viewreset resize', draw)
      if (canvas.parentNode) {
        canvas.parentNode.removeChild(canvas)
      }
    }
  }, [map, riskMatrix, simData, layers, selectedCell])

  return null
}

function FocusController({ focusTarget }) {
  const map = useMap()
  useEffect(() => {
    if (!focusTarget) {
      map.fitBounds(
        [
          [GRID_BOUNDS.south, GRID_BOUNDS.west],
          [GRID_BOUNDS.north, GRID_BOUNDS.east],
        ],
        { padding: [24, 24], maxZoom: 13 }
      )
      return
    }
    map.flyTo(focusTarget, Math.max(map.getZoom(), 14), { duration: 0.45 })
  }, [map, focusTarget])
  return null
}

function GridInteractionHandler({ onSelectCell, onHoverCoord }) {
  useMapEvents({
    click(e) {
      if (!onSelectCell) return
      const { lat, lng } = e.latlng
      if (
        lat <= GRID_BOUNDS.north &&
        lat >= GRID_BOUNDS.south &&
        lng >= GRID_BOUNDS.west &&
        lng <= GRID_BOUNDS.east
      ) {
        const row = Math.min(GRID_SIZE - 1, Math.max(0, Math.floor((GRID_BOUNDS.north - lat) / GRID_BOUNDS.latStep)))
        const col = Math.min(GRID_SIZE - 1, Math.max(0, Math.floor((lng - GRID_BOUNDS.west) / GRID_BOUNDS.lngStep)))
        onSelectCell({ row, col, lat, lng })
      }
    },
    mousemove(e) {
      if (onHoverCoord) onHoverCoord(e.latlng)
    },
  })
  return null
}

export default function WildfireMapCanvas({
  riskMatrix,
  simData,
  layers,
  selectedCell,
  onSelectCell,
  onHoverCoord,
  focusTarget,
  zoom = 13,
  units = DEMO_RESPONSE_UNITS,
  safetyOverlays = null,
  impactOverlays = null,
}) {
  const unitIcons = useMemo(() => {
    const map = {}
    for (const unit of units) {
      const uid = unit.id || unit.unit_id
      if (uid) map[uid] = createUnitIcon(unit)
    }
    return map
  }, [units])

  const selectedBounds = selectedCell ? cellToBounds(selectedCell.row, selectedCell.col) : null

  return (
    <MapContainer
      center={MAP_CENTER}
      zoom={zoom}
      minZoom={11}
      maxZoom={17}
      scrollWheelZoom={true}
      zoomControl={true}
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      />

      <GridCanvasOverlay
        riskMatrix={riskMatrix}
        simData={simData}
        layers={layers}
        selectedCell={selectedCell}
      />

      <FocusController focusTarget={focusTarget} />

      <GridInteractionHandler
        onSelectCell={onSelectCell}
        onHoverCoord={onHoverCoord}
      />

      {selectedBounds && (
        <Rectangle
          bounds={selectedBounds}
          pathOptions={{ color: '#ffffff', weight: 1.5, fillOpacity: 0 }}
        />
      )}

      {layers.responseUnits &&
        units
          .filter((unit) => Number.isInteger(unit.row) && Number.isInteger(unit.col))
          .map((unit) => {
            const uid = unit.id || unit.unit_id
            return (
              <Marker
                key={uid}
                position={cellToLatLng(unit.row, unit.col)}
                icon={unitIcons[uid]}
              >
                <Popup>
                  <div style={{ minWidth: 200, fontSize: 13, lineHeight: 1.45 }}>
                    <div style={{ fontWeight: 600, marginBottom: 4, color: '#141715' }}>
                      {unit.callsign || unit.unit_name || uid}{' '}
                      <span style={{ color: '#58605c' }}>({uid})</span>
                    </div>
                    <div style={{ color: '#3b433f', fontSize: 12, marginBottom: 5 }}>
                      {unit.type || unit.unit_type || 'Unit'}
                      {unit.sector ? ` · ${unit.sector}` : ''}
                    </div>
                    <div style={{ fontSize: 12, marginBottom: 4, color: '#141715' }}>
                      Status: {unit.status}{' '}
                      {unit.crew != null ? `(${unit.crew} personnel)` : ''}
                    </div>
                    {unit.task && (
                      <div style={{ fontSize: 12, color: '#3b433f' }}>{unit.task}</div>
                    )}
                    <div style={{ fontSize: 12, color: '#58605c', marginTop: 5 }}>
                      Cell R{unit.row}:C{unit.col}
                    </div>
                  </div>
                </Popup>
              </Marker>
            )
          })}

      {safetyOverlays?.stations
        ?.filter(
          (station) =>
            Number.isInteger(station.row) &&
            Number.isInteger(station.col) &&
            station.row >= 0 &&
            station.row < 64 &&
            station.col >= 0 &&
            station.col < 64
        )
        .map((station) => (
        <CircleMarker
          key={station.station_id}
          center={cellToLatLng(station.row, station.col)}
          radius={7}
          pathOptions={{ color: '#ffffff', weight: 1.5, fillColor: '#27734f', fillOpacity: 0.9 }}
        >
          <Popup>
            <div style={{ minWidth: 180, fontSize: 12, lineHeight: 1.45 }}>
              <strong>{station.station_name}</strong> ({station.station_id})
              <div>Status: {station.status}</div>
              <div>Committed: {station.personnel_committed} personnel</div>
              <div>Cell R{station.row}:C{station.col}</div>
            </div>
          </Popup>
        </CircleMarker>
      ))}

      {safetyOverlays?.alerts
        ?.filter(
          (alert) =>
            Number.isInteger(alert.row) &&
            Number.isInteger(alert.col) &&
            alert.row >= 0 &&
            alert.row < 64 &&
            alert.col >= 0 &&
            alert.col < 64
        )
        .map((alert) => {
        const isSelected = safetyOverlays.selectedAlertId === alert.alert_id
        const sevColor =
          alert.alert_severity === 'CRITICAL'
            ? '#c4372d'
            : alert.alert_severity === 'HIGH'
              ? '#b86e18'
              : alert.alert_severity === 'MODERATE'
                ? '#7b6f2b'
                : '#27734f'
        return (
          <CircleMarker
            key={alert.alert_id}
            center={cellToLatLng(alert.row, alert.col)}
            radius={isSelected ? 12 : alert.alert_severity === 'CRITICAL' ? 10 : 8}
            pathOptions={{
              color: isSelected ? '#ffffff' : sevColor,
              weight: isSelected ? 3 : 2,
              fillColor: sevColor,
              fillOpacity: isSelected ? 0.45 : 0.25,
            }}
          >
            <Popup>
              <div style={{ minWidth: 200, fontSize: 12, lineHeight: 1.45 }}>
                <strong>{alert.firefighter_id}</strong> · {alert.alert_severity}
                <div>Station: {alert.assigned_station}</div>
                <div>{alert.alert_reason}</div>
                <div>Cell R{alert.row}:C{alert.col}</div>
              </div>
            </Popup>
          </CircleMarker>
        )
      })}

      {impactOverlays?.actualRegions?.map((reg) => {
        const [[south, west]] = [cellToBounds(reg.bounds.max_row, reg.bounds.min_col)[0]]
        const [, [north, east]] = cellToBounds(reg.bounds.min_row, reg.bounds.max_col)
        return (
          <Rectangle
            key={reg.region_id}
            bounds={[[south, west], [north, east]]}
            pathOptions={{ color: '#c4372d', weight: 2, fillColor: '#c4372d', fillOpacity: 0.16 }}
          >
            <Popup>
              <div style={{ fontSize: 12 }}>
                <strong>Actual Affected: {reg.region_name}</strong>
              </div>
            </Popup>
          </Rectangle>
        )
      })}

      {impactOverlays?.threatenedRegions?.map((reg) => {
        const [[south, west]] = [cellToBounds(reg.bounds.max_row, reg.bounds.min_col)[0]]
        const [, [north, east]] = cellToBounds(reg.bounds.min_row, reg.bounds.max_col)
        return (
          <Rectangle
            key={reg.region_id}
            bounds={[[south, west], [north, east]]}
            pathOptions={{ color: '#b86e18', weight: 2, dashArray: '5 4', fillColor: '#b86e18', fillOpacity: 0.12 }}
          >
            <Popup>
              <div style={{ fontSize: 12 }}>
                <strong>Currently Threatened: {reg.region_name}</strong>
              </div>
            </Popup>
          </Rectangle>
        )
      })}

      {impactOverlays?.predictedRegions?.map((reg) => {
        const [[south, west]] = [cellToBounds(reg.bounds.max_row, reg.bounds.min_col)[0]]
        const [, [north, east]] = cellToBounds(reg.bounds.min_row, reg.bounds.max_col)
        return (
          <Rectangle
            key={reg.region_id}
            bounds={[[south, west], [north, east]]}
            pathOptions={{ color: '#7b6f2b', weight: 1.5, dashArray: '2 4', fillColor: '#b86e18', fillOpacity: 0.08 }}
          >
            <Popup>
              <div style={{ fontSize: 12 }}>
                <strong>Predicted Exposure ({reg.prediction_step}): {reg.region_name}</strong>
              </div>
            </Popup>
          </Rectangle>
        )
      })}
    </MapContainer>
  )
}
