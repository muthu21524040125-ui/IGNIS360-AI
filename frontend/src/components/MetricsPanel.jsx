function formatNumber(value, digits = 1) {
  return Number.isFinite(value) ? value.toLocaleString(undefined, { maximumFractionDigits: digits }) : '—'
}

function formatDuration(seconds) {
  if (!Number.isFinite(seconds)) return '—'
  if (seconds < 60) return `${formatNumber(seconds, 0)} sec`
  const minutes = Math.floor(seconds / 60)
  const remainingSeconds = Math.round(seconds % 60)
  return remainingSeconds ? `${minutes}m ${remainingSeconds}s` : `${minutes}m`
}

const METRICS = [
  { key: 'total_burned_cells', label: 'Burned cells', format: (value) => formatNumber(value, 0) },
  { key: 'burned_area_percent', label: 'Burned area', format: (value) => `${formatNumber(value)}%` },
  { key: 'active_fire_cells', label: 'Active fire cells', format: (value) => formatNumber(value, 0) },
  { key: 'fire_spread_rate_cells_per_step', label: 'Spread rate', format: (value) => `${formatNumber(value, 0)} cells / step` },
  { key: 'time_elapsed_seconds', label: 'Modelled elapsed time', format: formatDuration },
  { key: 'resource_consumption', label: 'Resources used', format: (value) => formatNumber(value) },
  { key: 'protected_area_percent', label: 'Protected area', format: (value) => `${formatNumber(value)}%` },
]

/**
 * Displays metrics derived from the latest persisted simulation update.
 */
export function MetricsPanel({ metrics = {}, status = 'idle' }) {
  return (
    <aside className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 shadow-xl">
      <div className="mb-4 flex items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Live metrics</h2>
          <p className="mt-1 text-xs text-slate-500">Calculated from grid state</p>
        </div>
        <span className="rounded-full border border-slate-700 px-2 py-1 text-[10px] uppercase tracking-wide text-slate-400">
          {status}
        </span>
      </div>
      <dl className="divide-y divide-slate-800">
        {METRICS.map(({ key, label, format }) => (
          <div className="flex items-center justify-between gap-3 py-3" key={key}>
            <dt className="text-xs text-slate-400">{label}</dt>
            <dd className="text-right font-mono text-xs font-medium text-slate-100">
              {metrics[key] == null ? '—' : format(metrics[key])}
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 text-[10px] leading-relaxed text-slate-500">
        Burned area includes active and burned cells. Time is model time; resource values are abstract units.
      </p>
    </aside>
  )
}
