import { useState } from 'react'

const COLORS = {
  rapid_movement_review: '#fb923c',
  acoustic_signal_review: '#a78bfa',
  species_cooccurrence_review: '#38bdf8',
}

/**
 * Anomaly locations with a time filter and review detail.
 */
export function BehaviorAnomalyMap({ anomalies = [] }) {
  const [selected, setSelected] = useState(null)
  const [timeLimit, setTimeLimit] = useState(24)
  const cutoff = Date.now() - timeLimit * 60 * 60 * 1000
  const visible = anomalies.filter((item) => !item.timestamp || new Date(item.timestamp).getTime() >= cutoff)
  const locations = visible.filter((item) => Number.isFinite(item.x) && Number.isFinite(item.y))
  const bounds = locations.reduce((range, item) => ({
    minX: Math.min(range.minX, item.x),
    maxX: Math.max(range.maxX, item.x),
    minY: Math.min(range.minY, item.y),
    maxY: Math.max(range.maxY, item.y),
  }), { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity })
  const plotX = (value) => ((value - bounds.minX) / (bounds.maxX - bounds.minX || 1)) * 90 + 5
  const plotY = (value) => 95 - ((value - bounds.minY) / (bounds.maxY - bounds.minY || 1)) * 90
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-center justify-between gap-3">
        <div><h2 className="text-sm font-semibold text-slate-100">Behavior review map</h2><p className="mt-1 text-xs text-slate-500">Anomaly flags require human review.</p></div>
        <label className="text-[10px] text-slate-500">Window
          <select className="ml-2 rounded border border-slate-700 bg-slate-950 p-1 text-slate-200" value={timeLimit} onChange={(event) => setTimeLimit(Number(event.target.value))}>
            <option value={6}>6h</option><option value={24}>24h</option><option value={168}>7d</option>
          </select>
        </label>
      </div>
      <div className="relative mt-3 h-56 overflow-hidden rounded-xl border border-slate-800 bg-slate-950">
        <svg viewBox="0 0 100 100" className="h-full w-full" role="img" aria-label="Behavior anomaly locations by severity">
          {[20, 40, 60, 80].map((point) => <g key={point}><path d={`M ${point} 0 V 100 M 0 ${point} H 100`} stroke="#1e293b" strokeWidth="0.3" /></g>)}
          {visible.map((anomaly) => {
            const x = Number.isFinite(anomaly.x) ? plotX(anomaly.x) : 50
            const y = Number.isFinite(anomaly.y) ? plotY(anomaly.y) : 50
            return <circle key={anomaly.id} cx={x} cy={y} r={2 + anomaly.severity * 4} fill={COLORS[anomaly.anomaly_type] || '#f87171'} fillOpacity={0.45 + anomaly.severity * 0.5} stroke="#f8fafc" strokeOpacity="0.4" strokeWidth="0.3" onClick={() => setSelected(anomaly)} className="cursor-pointer" />
          })}
        </svg>
      </div>
      {selected && <div className="mt-2 rounded-lg bg-slate-950 p-3 text-xs"><strong className="text-slate-200">{selected.anomaly_type}</strong>{selected.is_synthetic && <span className="ml-2 text-[9px] text-amber-300">synthetic</span>}<p className="mt-1 text-slate-400">{selected.description}</p><p className="mt-1 text-[10px] text-slate-500">{new Date(selected.timestamp).toLocaleString()} · severity {Math.round(selected.severity * 100)}%</p></div>}
      <p className="mt-2 text-[10px] text-slate-500">{visible.length} flags in selected time window.</p>
    </section>
  )
}
