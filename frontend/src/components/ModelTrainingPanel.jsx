import { useEffect, useState } from 'react'

/**
 * Configure training and display an asynchronous training run.
 */
export function ModelTrainingPanel({ datasets = [], onTrain, run, onEvaluate, models = [], busy = false }) {
  const [datasetId, setDatasetId] = useState('')
  const [targetColumn, setTargetColumn] = useState('')
  const [algorithm, setAlgorithm] = useState('random_forest')
  const selectedDataset = datasets.find((dataset) => dataset.id === datasetId)
  useEffect(() => {
    if (!datasets.some((dataset) => dataset.id === datasetId)) {
      setDatasetId(datasets.find((item) => item.columns?.length)?.id || '')
    }
  }, [datasets, datasetId])
  useEffect(() => {
    if (selectedDataset && !selectedDataset.columns.includes(targetColumn)) {
      setTargetColumn(selectedDataset.columns[0] || '')
    }
  }, [selectedDataset, targetColumn])
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Model training</h2>
      <div className="mt-3 grid gap-2 sm:grid-cols-3">
        <label className="text-[10px] text-slate-500">Labeled dataset<select value={datasetId} onChange={(event) => setDatasetId(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-xs text-slate-200"><option value="">Select CSV</option>{datasets.filter((item) => item.columns?.length).map((dataset) => <option value={dataset.id} key={dataset.id}>{dataset.name}</option>)}</select></label>
        <label className="text-[10px] text-slate-500">Target label<select value={targetColumn} onChange={(event) => setTargetColumn(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-xs text-slate-200">{(selectedDataset?.columns || []).map((column) => <option key={column}>{column}</option>)}</select></label>
        <label className="text-[10px] text-slate-500">Algorithm<select value={algorithm} onChange={(event) => setAlgorithm(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-xs text-slate-200"><option value="random_forest">Random forest</option><option value="gradient_boosting">Gradient boosting</option><option value="xgboost">XGBoost (optional)</option></select></label>
      </div>
      <button type="button" disabled={busy || !datasetId || !targetColumn} onClick={() => onTrain({ dataset_id: datasetId, target_column: targetColumn, algorithm })} className="mt-3 rounded-lg bg-violet-500/10 px-3 py-2 text-xs text-violet-200 disabled:opacity-40">{busy ? 'Starting…' : 'Train model'}</button>
      {run && <div className="mt-3 rounded-xl bg-slate-950 p-3"><div className="flex justify-between text-xs"><strong className="text-slate-300">Training run</strong><span className="text-slate-400">{run.status}</span></div><div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-800"><div className="h-full bg-violet-400 transition-all" style={{ width: `${Math.min(100, run.progress * 100)}%` }} /></div><p className="mt-2 text-[10px] text-slate-500">{run.message}{run.model?.error_message ? ` — ${run.model.error_message}` : ''}</p></div>}
      <div className="mt-4 space-y-2">{models.filter((model) => model.status === 'ready').map((model) => <div key={model.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-950 p-3"><div><strong className="block text-xs text-slate-300">{model.name}</strong><span className="text-[10px] text-slate-500">{model.algorithm} · F1 {Number(model.metrics?.f1_macro || 0).toFixed(3)}</span></div><button type="button" disabled={busy || !datasetId} onClick={() => onEvaluate(model.id, datasetId)} className="text-[10px] text-cyan-300 disabled:opacity-40">Evaluate on selected dataset</button></div>)}</div>
    </section>
  )
}
