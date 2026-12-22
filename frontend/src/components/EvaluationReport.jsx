import { useState } from 'react'
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

function downloadReport(filename, content, mimeType) {
  const url = URL.createObjectURL(new Blob([content], { type: mimeType }))
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}

/**
 * Inspect a recorded confusion matrix and binary ROC curve.
 */
export function EvaluationReport({ model }) {
  const [expanded, setExpanded] = useState(false)
  const metrics = model?.metrics || {}
  const labels = metrics.labels || []
  const matrix = metrics.confusion_matrix || {}
  const roc = metrics.roc_curve || []
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-center justify-between"><div><h2 className="text-sm font-semibold text-slate-100">Evaluation report</h2><p className="mt-1 text-[10px] text-slate-500">Metrics summarize the selected model run, not field performance.</p></div>{model && <button type="button" onClick={() => setExpanded((value) => !value)} className="text-[10px] text-cyan-300">{expanded ? 'Collapse' : 'Expand'}</button>}</div>
      {!model ? <p className="mt-4 text-xs text-slate-500">Select a completed model to inspect results.</p> : <>
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" onClick={() => downloadReport('ignis-model-evaluation.json', JSON.stringify({ model: { id: model.id, name: model.name, algorithm: model.algorithm }, metrics }, null, 2), 'application/json')} className="rounded-lg border border-slate-700 px-3 py-2 text-[10px] text-slate-300">Export JSON</button>
          <button type="button" onClick={() => {
            const rows = [['class', 'precision', 'recall', 'f1', 'support'], ...Object.entries(metrics.per_class || {}).map(([label, values]) => [label, values.precision, values.recall, values.f1, values.support])]
            const csv = rows.map((row) => row.map((value) => `"${String(value ?? '').replaceAll('"', '""')}"`).join(',')).join('\n')
            downloadReport('ignis-model-per-class-metrics.csv', csv, 'text/csv')
          }} className="rounded-lg border border-slate-700 px-3 py-2 text-[10px] text-slate-300">Export CSV</button>
          <button type="button" onClick={() => {
            const text = [
              `Model: ${model.name}`,
              `Algorithm: ${model.algorithm}`,
              `Accuracy: ${metrics.accuracy ?? 'not available'}`,
              `Macro precision: ${metrics.precision_macro ?? 'not available'}`,
              `Macro recall: ${metrics.recall_macro ?? 'not available'}`,
              `Macro F1: ${metrics.f1_macro ?? 'not available'}`,
              `Evaluation samples: ${metrics.sample_count ?? 'not available'}`,
              'Scores summarize the selected dataset split; they are not field performance estimates.',
            ].join('\n')
            downloadReport('ignis-model-evaluation-summary.txt', text, 'text/plain')
          }} className="rounded-lg border border-slate-700 px-3 py-2 text-[10px] text-slate-300">Export summary</button>
        </div>
        <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">{[['Accuracy', metrics.accuracy], ['Precision', metrics.precision_macro], ['Recall', metrics.recall_macro], ['Macro F1', metrics.f1_macro]].map(([label, value]) => <div key={label} className="rounded-lg bg-slate-950 p-3"><span className="text-[9px] text-slate-500">{label}</span><p className="mt-1 font-mono text-lg text-slate-100">{Number.isFinite(value) ? Number(value).toFixed(3) : '—'}</p></div>)}</div>
        {metrics.accuracy_95_percent_interval && <p className="mt-2 text-[10px] text-slate-500">Accuracy 95% bootstrap interval: {metrics.accuracy_95_percent_interval.map((value) => Number(value).toFixed(3)).join('–')} · {metrics.uncertainty_method}</p>}
        {expanded && <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <div className="overflow-auto"><h3 className="mb-2 text-xs text-slate-300">Confusion matrix</h3><table className="min-w-full text-[10px]"><thead><tr><th className="p-2 text-slate-500">Actual / predicted</th>{labels.map((label) => <th key={label} className="p-2 text-slate-500">{label}</th>)}</tr></thead><tbody>{labels.map((label) => <tr key={label}><th className="p-2 text-left text-slate-400">{label}</th>{labels.map((predicted) => <td key={predicted} className="p-2 text-center text-slate-200">{matrix[label]?.[predicted] ?? 0}</td>)}</tr>)}</tbody></table></div>
          <div><h3 className="mb-2 text-xs text-slate-300">ROC curve {metrics.roc_auc != null && `(AUC ${Number(metrics.roc_auc).toFixed(3)})`}</h3>{roc.length ? <div className="h-48"><ResponsiveContainer width="100%" height="100%"><LineChart data={roc}><XAxis dataKey="false_positive_rate" type="number" domain={[0, 1]} tick={{ fill: '#64748b', fontSize: 9 }} /><YAxis type="number" domain={[0, 1]} tick={{ fill: '#64748b', fontSize: 9 }} /><Tooltip contentStyle={{ background: '#0f172a', border: '1px solid #334155', fontSize: 10 }} /><Line dataKey="true_positive_rate" stroke="#34d399" dot={false} /></LineChart></ResponsiveContainer></div> : <p className="rounded-lg bg-slate-950 p-4 text-xs text-slate-500">ROC is available for binary classifiers only.</p>}</div>
        </div>}
      </>}
    </section>
  )
}
