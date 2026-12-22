import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

/**
 * Sample-based biodiversity and disruption summary.
 */
export function EcosystemHealthDashboard({ status = {}, disruptions = [] }) {
  const chartData = disruptions.map((item) => ({
    region: item.region,
    score: item.disruption_score,
  }))
  const index = status.biodiversity || {}
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Ecosystem sample dashboard</h2>
      <p className="mt-1 text-xs text-slate-500">Observation diversity is not a population or habitat-area estimate.</p>
      <div className="mt-3 grid grid-cols-2 gap-2">
        {[['Species richness', index.species_richness], ['Shannon diversity', index.shannon_diversity], ['Observed records', status.observed_records], ['Synthetic records', status.synthetic_records]].map(([label, value]) => <div className="rounded-lg bg-slate-950 p-3" key={label}><p className="text-[10px] text-slate-500">{label}</p><p className="mt-1 font-mono text-lg text-slate-100">{Number.isFinite(value) ? Number(value).toFixed(2) : '—'}</p></div>)}
      </div>
      <div className="mt-4 h-44">
        {chartData.length ? <ResponsiveContainer width="100%" height="100%"><BarChart data={chartData}><CartesianGrid stroke="#1e293b" strokeDasharray="3 3" /><XAxis dataKey="region" tick={{ fill: '#94a3b8', fontSize: 9 }} /><YAxis domain={[0, 1]} tick={{ fill: '#64748b', fontSize: 9 }} /><Tooltip contentStyle={{ background: '#0f172a', border: '1px solid #334155', fontSize: 10 }} /><Bar dataKey="score" fill="#a78bfa" /></BarChart></ResponsiveContainer> : <div className="grid h-full place-items-center rounded-xl border border-dashed border-slate-800 text-xs text-slate-500">No disruption time series to chart.</div>}
      </div>
      <p className="mt-2 text-[10px] text-slate-500">{status.limitations || 'Habitat-loss and recovery estimates require validated spatial and longitudinal datasets.'}</p>
    </section>
  )
}
