import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

const CHARTS = [
  {
    key: 'burnedAreaPercent',
    title: 'Burned area',
    unit: '%',
    color: '#f97316',
  },
  {
    key: 'containmentSteps',
    title: 'Time to containment',
    unit: 'steps',
    color: '#38bdf8',
  },
  {
    key: 'resourceEfficiency',
    title: 'Protected area / resource unit',
    unit: 'percentage points per unit',
    color: '#34d399',
  },
]

function exportScenarios(scenarios) {
  const blob = new Blob([JSON.stringify(scenarios, null, 2)], {
    type: 'application/json',
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'ignis-scenario-comparison.json'
  link.click()
  URL.revokeObjectURL(url)
}

/**
 * Runs and compares deterministic baseline and suppression strategy scenarios.
 */
export function ScenarioComparison({
  scenarios = [],
  onRun,
  loading = false,
  disabled = false,
}) {
  const chartData = scenarios.map((scenario) => ({
    name: scenario.name,
    ...scenario,
  }))

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 shadow-xl">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Scenario comparison</h2>
          <p className="mt-1 max-w-2xl text-xs leading-relaxed text-slate-500">
            All strategies share the simulation seed and environment. Suppression tactics are illustrative assumptions, not validated operational strategies.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={disabled || loading}
            onClick={() => void onRun()}
            className="rounded-lg bg-emerald-500 px-3 py-2 text-xs font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? 'Running scenarios…' : 'Run three scenarios'}
          </button>
          <button
            type="button"
            disabled={!scenarios.length}
            onClick={() => exportScenarios(scenarios)}
            className="rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium text-slate-300 transition hover:border-slate-500 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Export results
          </button>
        </div>
      </div>

      {scenarios.length ? (
        <div className="mt-5 grid gap-5 lg:grid-cols-3">
          {CHARTS.map(({ key, title, unit, color }) => (
            <div className="min-w-0 rounded-xl border border-slate-800 bg-slate-950/60 p-3" key={key}>
              <h3 className="mb-2 text-xs font-medium text-slate-300">{title}</h3>
              <div className="h-48" role="img" aria-label={`${title} comparison chart in ${unit}`}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 8, right: 4, bottom: 4, left: -22 }}>
                    <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                    <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <YAxis tick={{ fill: '#64748b', fontSize: 9 }} />
                    <Tooltip
                      contentStyle={{
                        background: '#0f172a',
                        border: '1px solid #334155',
                        borderRadius: 8,
                        fontSize: 11,
                      }}
                      formatter={(value) => [value == null ? 'Not contained' : `${Number(value).toFixed(2)} ${unit}`, title]}
                    />
                    <Bar dataKey={key} fill={color} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="mt-5 rounded-xl border border-dashed border-slate-800 px-4 py-10 text-center text-xs text-slate-500">
          Run the three seeded scenarios to persist results and view comparisons.
        </div>
      )}
    </section>
  )
}
