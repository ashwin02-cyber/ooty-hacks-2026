import { useEffect, useRef } from 'react'
import { GRID_SIZE } from '../data/demoWildfireData'

export default function SchematicGridCanvas({
  riskMatrix,
  simData,
  layers,
  selectedCell,
  onSelectCell,
  onHoverCell,
  units = null,
  stations = null,
}) {
  const canvasRef = useRef(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const size = 512
    const dpr = window.devicePixelRatio || 1
    canvas.width = size * dpr
    canvas.height = size * dpr
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

    ctx.fillStyle = '#222725'
    ctx.fillRect(0, 0, size, size)

    const cellSize = size / GRID_SIZE
    const state = simData?.state
    const containmentMask = simData?.containmentMask
    const spreadProb = simData?.spreadProb
    const hasState = Boolean(state && typeof state.length === 'number')
    const hasRisk = Boolean(riskMatrix && typeof riskMatrix.length === 'number')

    for (let r = 0; r < GRID_SIZE; r++) {
      for (let c = 0; c < GRID_SIZE; c++) {
        const idx = r * GRID_SIZE + c
        const x = c * cellSize
        const y = r * cellSize

        if (layers?.riskZones && hasRisk && idx < riskMatrix.length) {
          const rk = riskMatrix[idx] ?? 0
          if (rk === 3) {
            ctx.fillStyle = 'rgba(217, 75, 67, 0.18)'
            ctx.fillRect(x, y, cellSize, cellSize)
          } else if (rk === 2) {
            ctx.fillStyle = 'rgba(217, 138, 43, 0.12)'
            ctx.fillRect(x, y, cellSize, cellSize)
          }
        }

        const cellState = hasState && idx < state.length ? (state[idx] ?? 0) : 0
        const isContained = Boolean(containmentMask && idx < containmentMask.length && containmentMask[idx] === 1)

        if (layers?.fireCells) {
          if (cellState === 1) {
            // burning
            ctx.fillStyle = 'rgba(196, 55, 45, 0.88)'
            ctx.fillRect(x, y, cellSize, cellSize)
          } else if (cellState === 2) {
            // burned
            ctx.fillStyle = 'rgba(59, 55, 53, 0.82)'
            ctx.fillRect(x, y, cellSize, cellSize)
          } else if (cellState === 3) {
            // non_fuel
            ctx.fillStyle = 'rgba(120, 128, 124, 0.45)'
            ctx.fillRect(x, y, cellSize, cellSize)
          } else if (cellState === 4) {
            // uninitialized
            ctx.fillStyle = 'rgba(30, 34, 32, 0.85)'
            ctx.fillRect(x, y, cellSize, cellSize)
          }

          if (isContained) {
            // Separate suppression/containment overlay
            ctx.strokeStyle = '#379367'
            ctx.lineWidth = 1.6
            ctx.strokeRect(x + 0.8, y + 0.8, cellSize - 1.6, cellSize - 1.6)
          }
        }

        if (layers?.predictedSpread && cellState === 0 && !isContained && (spreadProb?.[idx] ?? 0) > 0.28) {
          ctx.fillStyle = 'rgba(184, 110, 24, 0.34)'
          ctx.fillRect(x, y, cellSize, cellSize)
        }
      }
    }

    if (layers?.gridLines) {
      ctx.strokeStyle = 'rgba(230, 232, 230, 0.14)'
      ctx.lineWidth = 0.5
      ctx.beginPath()
      for (let i = 0; i <= GRID_SIZE; i++) {
        const p = Math.round(i * cellSize) + 0.5
        ctx.moveTo(p, 0)
        ctx.lineTo(p, size)
        ctx.moveTo(0, p)
        ctx.lineTo(size, p)
      }
      ctx.stroke()
    }

    if (selectedCell && typeof selectedCell.row === 'number' && typeof selectedCell.col === 'number') {
      const sx = selectedCell.col * cellSize
      const sy = selectedCell.row * cellSize
      ctx.strokeStyle = '#ffffff'
      ctx.lineWidth = 1.8
      ctx.strokeRect(sx, sy, cellSize, cellSize)
    }

    if (layers?.responseUnits && Array.isArray(stations)) {
      for (const st of stations) {
        if (typeof st.row !== 'number' || typeof st.col !== 'number') continue
        const cx = (st.col + 0.5) * cellSize
        const cy = (st.row + 0.5) * cellSize
        ctx.fillStyle = '#27734f'
        ctx.strokeStyle = '#ffffff'
        ctx.lineWidth = 1.2
        ctx.fillRect(cx - 3.5, cy - 3.5, 7, 7)
        ctx.strokeRect(cx - 3.5, cy - 3.5, 7, 7)
      }
    }

    if (layers?.responseUnits && Array.isArray(units)) {
      for (const u of units) {
        if (typeof u.row !== 'number' || typeof u.col !== 'number') continue
        const cx = (u.col + 0.5) * cellSize
        const cy = (u.row + 0.5) * cellSize
        ctx.beginPath()
        ctx.arc(cx, cy, 3.5, 0, Math.PI * 2)
        ctx.fillStyle = u.status === 'deployed' ? '#d4882a' : '#379367'
        ctx.fill()
        ctx.strokeStyle = '#ffffff'
        ctx.lineWidth = 1.2
        ctx.stroke()
      }
    }
  }, [riskMatrix, simData, layers, selectedCell, units, stations])

  const getCellFromEvent = (e) => {
    const canvas = canvasRef.current
    if (!canvas) return null
    const rect = canvas.getBoundingClientRect()
    const x = e.clientX - rect.left
    const y = e.clientY - rect.top
    const col = Math.min(GRID_SIZE - 1, Math.max(0, Math.floor((x / rect.width) * GRID_SIZE)))
    const row = Math.min(GRID_SIZE - 1, Math.max(0, Math.floor((y / rect.height) * GRID_SIZE)))
    return { row, col, lat: null, lng: null }
  }

  return (
    <div className="fl-schematic-stage" data-testid="schematic-grid-canvas">
      <div className="fl-schematic-frame">
        <canvas
          ref={canvasRef}
          className="fl-schematic-canvas"
          onClick={(e) => {
            const cell = getCellFromEvent(e)
            if (cell && onSelectCell) onSelectCell(cell)
          }}
          onMouseMove={(e) => {
            const cell = getCellFromEvent(e)
            if (cell && onHoverCell) onHoverCell(cell)
          }}
        />
      </div>
    </div>
  )
}
