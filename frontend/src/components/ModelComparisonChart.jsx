import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

/**
 * Compare recorded held-out evaluation metrics.
 */
export function ModelComparisonChart({ models = [] }) {
  const data = models.map((model) => ({
    name: model.name?.slice(0, 20) || model.algorithm,
    accuracy: model.accuracy ?? model.metrics?.accuracy ?? 0,
    f1: model.f1_macro ?? model.metrics?.f1_macro ?? 0,
    precision: model.precision_macro ?? model.metrics?.precision_macro ?? 0,
    recall: model.recall_macro ?? model.metrics?.recall_macro ?? 0,
  }))
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Model comparison</h2>
      <p className="mt-1 text-[10px] text-slate-500">Held-out scores are comparable only across equivalent datasets and splits.</p>
      <div className="mt-3 h-64">{data.length ? <ResponsiveContainer width="100%" height="100%"><BarChart data={data}><CartesianGrid stroke="#1e293b" strokeDasharray="3 3" /><XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 9 }} /><YAxis domain={[0, 1]} tick={{ fill: '#64748b', fontSize: 9 }} /><Tooltip contentStyle={{ background: '#0f172a', border: '1px solid #334155', fontSize: 10 }} /><Bar dataKey="accuracy" fill="#38bdf8" /><Bar dataKey="f1" fill="#a78bfa" /><Bar dataKey="precision" fill="#34d399" /><Bar dataKey="recall" fill="#fb923c" /></BarChart></ResponsiveContainer> : <div className="grid h-full place-items-center rounded-xl border border-dashed border-slate-800 text-xs text-slate-500">No completed model runs to compare.</div>}</div>
      <div className="mt-2 flex gap-3 text-[9px] text-slate-500"><span>Accuracy</span><span>Macro F1</span><span>Macro precision</span><span>Macro recall</span></div>
    </section>
  )
}
