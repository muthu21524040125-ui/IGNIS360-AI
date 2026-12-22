import { useEffect, useMemo, useRef } from 'react'

const CELL_COLORS = {
  UNBURNED: '#287044',
  BURNING: '#f28c28',
  BURNED: '#3a4146',
  SUPPRESSED: '#2889c7',
}
const HIGH_INTENSITY_COLOR = '#ef4444'
const TRANSITION_DURATION_MS = 240

function stateName(value) {
  if (typeof value === 'string') return value.toUpperCase()
  return ['UNBURNED', 'BURNING', 'BURNED', 'SUPPRESSED'][value] || 'UNBURNED'
}

function parseColor(color) {
  const value = Number.parseInt(color.slice(1), 16)
  return [(value >> 16) & 255, (value >> 8) & 255, value & 255]
}

function blendColor(from, to, progress) {
  const start = parseColor(from)
  const end = parseColor(to)
  return `rgb(${start.map((channel, index) => Math.round(channel + (end[index] - channel) * progress)).join(',')})`
}

/**
 * Draws a simulation state grid to a high-DPI canvas. Fire age is used only
 * as a visual intensity proxy; it is not a physical fire-intensity estimate.
 */
export function FireVisualization({
  fireStateGrid = [],
  fireIntensityGrid = [],
  selectedCells = [],
  selectionEnabled = false,
  onSelectCell,
}) {
  const canvasRef = useRef(null)
  const containerRef = useRef(null)
  const previousGridRef = useRef(null)
  const previousIntensityRef = useRef(null)
  const drawingRef = useRef(false)
  const selectedKeys = useMemo(
    () => new Set(selectedCells.map(({ row, col }) => `${row}:${col}`)),
    [selectedCells],
  )

  useEffect(() => {
    const container = containerRef.current
    if (!container) return undefined

    const measure = () => {
      const canvas = canvasRef.current
      if (!canvas) return
      const ratio = window.devicePixelRatio || 1
      const bounds = container.getBoundingClientRect()
      canvas.width = Math.max(1, Math.round(bounds.width * ratio))
      canvas.height = Math.max(1, Math.round(bounds.height * ratio))
      canvas.style.width = `${bounds.width}px`
      canvas.style.height = `${bounds.height}px`
    }

    if (typeof ResizeObserver !== 'undefined') {
      const observer = new ResizeObserver(measure)
      observer.observe(container)
      measure()
      return () => observer.disconnect()
    }

    window.addEventListener('resize', measure)
    measure()
    return () => window.removeEventListener('resize', measure)
  }, [])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || !fireStateGrid.length || !fireStateGrid[0]?.length) return undefined

    const context = canvas.getContext('2d')
    if (!context) return undefined

    const previousGrid = previousGridRef.current || fireStateGrid
    const previousIntensity = previousIntensityRef.current || fireIntensityGrid
    previousGridRef.current = fireStateGrid
    previousIntensityRef.current = fireIntensityGrid

    const rows = fireStateGrid.length
    const cols = fireStateGrid[0].length
    const ratio = window.devicePixelRatio || 1
    const width = canvas.width / ratio
    const height = canvas.height / ratio
    const cellWidth = width / cols
    const cellHeight = height / rows
    const startedAt = performance.now()
    let frameId

    const draw = (timestamp) => {
      const progress = Math.min(1, (timestamp - startedAt) / TRANSITION_DURATION_MS)
      context.setTransform(ratio, 0, 0, ratio, 0, 0)
      context.clearRect(0, 0, width, height)

      for (let row = 0; row < rows; row += 1) {
        for (let col = 0; col < cols; col += 1) {
          const currentName = stateName(fireStateGrid[row][col])
          const oldName = stateName(previousGrid[row]?.[col] ?? fireStateGrid[row][col])
          const currentIntensity = fireIntensityGrid[row]?.[col] || 0
          const oldIntensity = previousIntensity[row]?.[col] || 0
          const currentColor =
            currentName === 'BURNING' && currentIntensity >= 0.66
              ? HIGH_INTENSITY_COLOR
              : CELL_COLORS[currentName] || CELL_COLORS.UNBURNED
          const oldColor =
            oldName === 'BURNING' && oldIntensity >= 0.66
              ? HIGH_INTENSITY_COLOR
              : CELL_COLORS[oldName] || CELL_COLORS.UNBURNED
          const key = `${row}:${col}`

          context.fillStyle = blendColor(oldColor, currentColor, progress)
          context.fillRect(
            col * cellWidth + 0.35,
            row * cellHeight + 0.35,
            Math.max(0, cellWidth - 0.7),
            Math.max(0, cellHeight - 0.7),
          )
          if (selectedKeys.has(key)) {
            context.strokeStyle = '#dbeafe'
            context.lineWidth = Math.max(1, Math.min(cellWidth, cellHeight) * 0.08)
            context.strokeRect(
              col * cellWidth + 0.5,
              row * cellHeight + 0.5,
              Math.max(0, cellWidth - 1),
              Math.max(0, cellHeight - 1),
            )
          }
        }
      }

      if (progress < 1) frameId = requestAnimationFrame(draw)
    }

    frameId = requestAnimationFrame(draw)
    return () => cancelAnimationFrame(frameId)
  }, [fireStateGrid, fireIntensityGrid, selectedKeys])

  const selectAtPointer = (event) => {
    if (!selectionEnabled || !onSelectCell || !fireStateGrid.length) return
    const bounds = event.currentTarget.getBoundingClientRect()
    const row = Math.floor(((event.clientY - bounds.top) / bounds.height) * fireStateGrid.length)
    const col = Math.floor(
      ((event.clientX - bounds.left) / bounds.width) * fireStateGrid[0].length,
    )
    if (row >= 0 && row < fireStateGrid.length && col >= 0 && col < fireStateGrid[0].length) {
      onSelectCell({ row, col })
    }
  }

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 shadow-xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Fire spread grid</h2>
          <p className="mt-1 text-xs text-slate-500">
            {fireStateGrid.length
              ? `${fireStateGrid.length} × ${fireStateGrid[0].length} cells · Prototype only`
              : 'Create a simulation to initialize the grid.'}
          </p>
        </div>
        <div className="flex flex-wrap gap-3 text-[11px] text-slate-400" aria-label="Fire state legend">
          {[
            ['Unburned', CELL_COLORS.UNBURNED],
            ['Active', CELL_COLORS.BURNING],
            ['High intensity proxy', HIGH_INTENSITY_COLOR],
            ['Burned', CELL_COLORS.BURNED],
            ['Suppressed', CELL_COLORS.SUPPRESSED],
          ].map(([label, color]) => (
            <span className="inline-flex items-center gap-1.5" key={label}>
              <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: color }} />
              {label}
            </span>
          ))}
        </div>
      </div>
      <div
        ref={containerRef}
        className={`relative h-[min(58vh,620px)] min-h-[320px] overflow-hidden rounded-xl border border-slate-800 bg-slate-950 ${
          selectionEnabled ? 'cursor-crosshair touch-none' : ''
        }`}
        onPointerDown={(event) => {
          if (!selectionEnabled) return
          drawingRef.current = true
          event.currentTarget.setPointerCapture(event.pointerId)
          selectAtPointer(event)
        }}
        onPointerMove={(event) => {
          if (drawingRef.current) selectAtPointer(event)
        }}
        onPointerUp={() => {
          drawingRef.current = false
        }}
        onPointerCancel={() => {
          drawingRef.current = false
        }}
        onLostPointerCapture={() => {
          drawingRef.current = false
        }}
      >
        {fireStateGrid.length > 0 ? (
          <canvas
            ref={canvasRef}
            className="block h-full w-full"
            role="img"
            aria-label="Canvas visualization of wildfire simulation cell states"
          />
        ) : (
          <div className="grid h-full place-items-center px-6 text-center text-sm text-slate-500">
            Configure the environment and create a simulation to view the grid.
          </div>
        )}
      </div>
      <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
        Research prototype: the red shade uses cell burn age as a display proxy, not measured fire intensity.
      </p>
    </section>
  )
}
