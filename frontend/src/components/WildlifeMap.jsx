import { useMemo, useState } from 'react'

const SPECIES_COLORS = {
  deer: '#34d399',
  elk: '#fbbf24',
  black_bear: '#c084fc',
  bear: '#c084fc',
  raptor: '#38bdf8',
  ground_bird: '#a3e635',
  frog: '#2dd4bf',
  snake: '#fb7185',
}

function formatTime(value) {
  if (!value) return 'No timestamp'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? 'Unknown time' : date.toLocaleString()
}

/**
 * Interactive SVG wildlife grid with trails and explicitly unvalidated routes.
 */
export function WildlifeMap({
  observations = [],
  tracks = [],
  corridors = [],
  fireCenter,
  fireGrid = [],
}) {
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const latest = useMemo(
    () => observations.reduce((mostRecent, item) =>
      !mostRecent || new Date(item.timestamp) > new Date(mostRecent.timestamp)
        ? item
        : mostRecent, null),
    [observations],
  )

  const translate = `${pan.x} ${pan.y}`
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Wildlife movement map</h2>
          <p className="mt-1 text-xs text-slate-500">
            {observations.length} observations · latest {formatTime(latest?.timestamp)}
          </p>
        </div>
        <div className="flex gap-1">
          <button type="button" className="map-control" onClick={() => setZoom((value) => Math.min(3, value + 0.25))} aria-label="Zoom in">+</button>
          <button type="button" className="map-control" onClick={() => setZoom((value) => Math.max(0.75, value - 0.25))} aria-label="Zoom out">−</button>
          <button type="button" className="map-control" onClick={() => setPan((value) => ({ ...value, x: value.x - 5 }))} aria-label="Pan left">←</button>
          <button type="button" className="map-control" onClick={() => setPan((value) => ({ ...value, x: value.x + 5 }))} aria-label="Pan right">→</button>
          <button type="button" className="map-control" onClick={() => setPan((value) => ({ ...value, y: value.y - 5 }))} aria-label="Pan up">↑</button>
          <button type="button" className="map-control" onClick={() => setPan((value) => ({ ...value, y: value.y + 5 }))} aria-label="Pan down">↓</button>
        </div>
      </div>
      <div className="h-[420px] overflow-hidden rounded-xl border border-slate-800 bg-slate-950">
        <svg viewBox="0 0 100 100" className="h-full w-full" role="img" aria-label="Wildlife observations, tracks, and unvalidated corridor candidates">
          <defs>
            <pattern id="wildlife-grid" width="5" height="5" patternUnits="userSpaceOnUse">
              <path d="M 5 0 L 0 0 0 5" fill="none" stroke="#1e293b" strokeWidth="0.15" />
            </pattern>
          </defs>
          <rect width="100" height="100" fill="url(#wildlife-grid)" />
          <g transform={`translate(${translate}) translate(50 50) scale(${zoom}) translate(-50 -50)`}>
            {fireGrid.flatMap((row, rowIndex) =>
              row.map((state, colIndex) => state === 1 || state === 2 ? (
                <rect
                  key={`fire-${rowIndex}-${colIndex}`}
                  x={colIndex / row.length * 100}
                  y={rowIndex / fireGrid.length * 100}
                  width={100 / row.length}
                  height={100 / fireGrid.length}
                  fill={state === 1 ? '#ef4444' : '#475569'}
                  fillOpacity={state === 1 ? 0.7 : 0.45}
                />
              ) : null),
            )}
            {fireCenter && (
              <circle
                cx={fireCenter.x}
                cy={fireCenter.y}
                r={fireCenter.radius || 8}
                fill="#ef4444"
                fillOpacity="0.12"
                stroke="#ef4444"
                strokeDasharray="1 1"
                strokeWidth="0.3"
              />
            )}
            {tracks.map((track) => (
              <polyline
                key={track.id}
                points={(track.positions || []).map((point) => `${point.x},${point.y}`).join(' ')}
                fill="none"
                stroke={SPECIES_COLORS[track.species] || '#94a3b8'}
                strokeOpacity="0.55"
                strokeWidth="0.55"
              />
            ))}
            {corridors.map((corridor) => (
              <line
                key={corridor.id}
                x1={corridor.start_x}
                y1={corridor.start_y}
                x2={corridor.end_x}
                y2={corridor.end_y}
                stroke="#22c55e"
                strokeDasharray="2 1"
                strokeWidth="1.1"
              />
            ))}
            {observations.filter((item) => Number.isFinite(item.x) && Number.isFinite(item.y)).map((item) => (
              <g key={item.id} aria-label={`${item.species}, confidence ${Math.round(item.confidence * 100)} percent`}>
                <circle
                  cx={item.x}
                  cy={item.y}
                  r="1.2"
                  fill={SPECIES_COLORS[item.species] || '#cbd5e1'}
                  stroke="#020617"
                  strokeWidth="0.35"
                />
                {item.is_synthetic && (
                  <circle cx={item.x} cy={item.y} r="2" fill="none" stroke="#f59e0b" strokeWidth="0.25" />
                )}
              </g>
            ))}
          </g>
        </svg>
      </div>
      <div className="mt-3 flex flex-wrap gap-3 text-[10px] text-slate-500">
        <span><i className="mr-1 inline-block h-2 w-2 rounded-full bg-emerald-400" />Mammal / species point</span>
        <span><i className="mr-1 inline-block h-2 w-2 rounded-full bg-amber-400" />Synthetic demo record</span>
        <span><i className="mr-1 inline-block h-0.5 w-4 bg-green-500" />Unvalidated route candidate</span>
        <span><i className="mr-1 inline-block h-2 w-2 rounded-full bg-rose-500" />Illustrative fire proximity</span>
      </div>
      <style>{`.map-control{min-width:28px;height:28px;border:1px solid #334155;border-radius:6px;background:#0f172a;color:#cbd5e1;font-size:13px}.map-control:hover{background:#1e293b}`}</style>
    </section>
  )
}
