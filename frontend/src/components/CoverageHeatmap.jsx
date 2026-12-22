import { useEffect, useRef } from 'react'

export function CoverageHeatmap({ coverage }) {
  const canvasRef = useRef(null)
  const heatmap = coverage?.heatmap || []

  useEffect(() => {
    const canvas = canvasRef.current
    const context = canvas?.getContext('2d')
    if (!canvas || !context) return
    const size = 64
    const cell = canvas.width / size
    context.fillStyle = '#0f172a'
    context.fillRect(0, 0, canvas.width, canvas.height)
    const maximum = Math.max(1, ...heatmap.map((item) => item.observation_count))
    for (const point of heatmap) {
      const intensity = Math.min(1, point.observation_count / maximum)
      context.fillStyle = `rgba(34, 211, 238, ${0.18 + intensity * 0.82})`
      context.fillRect(point.col * cell, point.row * cell, cell, cell)
    }
    context.strokeStyle = 'rgba(148, 163, 184, 0.12)'
    context.lineWidth = 0.5
    for (let index = 0; index <= size; index += 8) {
      const position = index * cell
      context.beginPath()
      context.moveTo(position, 0)
      context.lineTo(position, canvas.height)
      context.moveTo(0, position)
      context.lineTo(canvas.width, position)
      context.stroke()
    }
  }, [heatmap])

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Observation coverage</h2>
          <p className="mt-1 text-[10px] text-slate-500">64 × 64 grid · brightness indicates recorded observations per cell</p>
        </div>
        <span className="text-sm font-semibold text-cyan-200">{coverage ? `${coverage.coverage_percent}%` : '—'}</span>
      </div>
      <canvas
        ref={canvasRef}
        width={512}
        height={512}
        role="img"
        aria-label={coverage ? `Observation coverage: ${coverage.covered_cells} of 4096 cells` : 'Observation coverage unavailable'}
        className="mt-3 aspect-square w-full max-w-[360px] rounded-lg border border-slate-800"
      />
      {coverage && <p className="mt-2 text-[10px] text-slate-500">{coverage.covered_cells} covered cells · {coverage.coverage_gaps} cells without records. {coverage.note}</p>}
      {!coverage && <p className="mt-2 text-xs text-slate-500">Coverage is unavailable until observations are present.</p>}
    </section>
  )
}
