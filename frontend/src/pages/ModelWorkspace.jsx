import { useCallback, useEffect, useMemo, useState } from 'react'
import { getUserFriendlyError } from '../services/api'
import mlService from '../services/mlService'
import { DatasetBrowser } from '../components/DatasetBrowser'
import { DatasetUploader } from '../components/DatasetUploader'
import { EvaluationReport } from '../components/EvaluationReport'
import { ModelComparisonChart } from '../components/ModelComparisonChart'
import { ModelTrainingPanel } from '../components/ModelTrainingPanel'
import { SystemReliabilityPanel } from '../components/SystemReliabilityPanel'

/**
 * Shared local dataset, model-training, and evaluation workspace.
 */
export default function ModelWorkspace({ title, mode = 'all' }) {
  const [datasets, setDatasets] = useState([])
  const [detail, setDetail] = useState(null)
  const [selectedDatasetId, setSelectedDatasetId] = useState('')
  const [models, setModels] = useState([])
  const [comparisons, setComparisons] = useState([])
  const [selectedModelId, setSelectedModelId] = useState('')
  const [trainingRun, setTrainingRun] = useState(null)
  const [evaluations, setEvaluations] = useState([])
  const [busy, setBusy] = useState(false)
  const [splitResult, setSplitResult] = useState(null)
  const [error, setError] = useState('')

  const selectedModel = useMemo(
    () => models.find((item) => item.id === selectedModelId),
    [models, selectedModelId],
  )

  const refresh = useCallback(async (signal) => {
    try {
      const [datasetResult, modelResult, comparisonResult, evaluationResult] = await Promise.all([
        mlService.getDatasets({ signal }),
        mlService.getModels({ signal }),
        mlService.compareModels({ signal }),
        mlService.getEvaluations({ signal }),
      ])
      setDatasets(datasetResult.datasets || [])
      setModels(modelResult.models || [])
      setComparisons(comparisonResult.models || [])
      setEvaluations(evaluationResult.evaluations || [])
      if (!selectedDatasetId && datasetResult.datasets?.length) setSelectedDatasetId(datasetResult.datasets[0].id)
      if (!selectedModelId && modelResult.models?.length) setSelectedModelId(modelResult.models[0].id)
    } catch (requestError) {
      if (!signal?.aborted) setError(getUserFriendlyError(requestError))
    }
  }, [selectedDatasetId, selectedModelId])

  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    return () => controller.abort()
  }, [refresh])

  useEffect(() => {
    if (!selectedDatasetId) {
      setDetail(null)
      return undefined
    }
    const controller = new AbortController()
    mlService.getDataset(selectedDatasetId, { signal: controller.signal })
      .then(setDetail)
      .catch((requestError) => {
        if (!controller.signal.aborted) setError(getUserFriendlyError(requestError))
      })
    return () => controller.abort()
  }, [selectedDatasetId])

  useEffect(() => {
    const runId = trainingRun?.training_run_id
    if (!runId || ['completed', 'failed'].includes(trainingRun.status)) return undefined
    const controller = new AbortController()
    let active = true
    let timer
    const poll = async () => {
      try {
        const status = await mlService.getTrainingStatus(runId, { signal: controller.signal })
        if (!active) return
        setTrainingRun((current) => ({ ...current, ...status }))
        if (['completed', 'failed'].includes(status.status)) {
          await refresh(controller.signal)
          return
        }
      } catch (requestError) {
        if (!controller.signal.aborted) setError(getUserFriendlyError(requestError))
      }
      if (active) timer = window.setTimeout(poll, 1200)
    }
    void poll()
    return () => {
      active = false
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [refresh, trainingRun?.training_run_id])

  const perform = useCallback(async (action) => {
    setBusy(true)
    setError('')
    try {
      const result = await action()
      await refresh()
      return result
    } catch (requestError) {
      setError(getUserFriendlyError(requestError))
      return undefined
    } finally {
      setBusy(false)
    }
  }, [refresh])

  const upload = useCallback((file, dataType) =>
    perform(async () => {
      const result = await mlService.uploadDataset(file, dataType)
      setSelectedDatasetId(result.id)
    }), [perform])

  const train = useCallback((payload) =>
    perform(async () => {
      const result = await mlService.trainModel(payload)
      setTrainingRun({ ...result, status: 'queued', progress: 0, message: 'Training queued.' })
    }), [perform])

  const evaluate = useCallback((modelId, datasetId) =>
    perform(async () => {
      const result = await mlService.evaluateModel(modelId, datasetId)
      setEvaluations((current) => [{ ...result, created_at: new Date().toISOString() }, ...current])
      setSelectedModelId(modelId)
    }), [perform])

  const split = useCallback(() => perform(async () => {
    const result = await mlService.splitDataset(selectedDatasetId)
    setSplitResult(result)
  }), [perform, selectedDatasetId])

  const latestEvaluation = evaluations.find((item) => item.model_id === selectedModelId)
  const reportModel = latestEvaluation
    ? { ...selectedModel, metrics: latestEvaluation.metrics }
    : selectedModel

  return (
    <div className="mx-auto max-w-[1500px] space-y-5 pb-10">
      <header>
        <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-cyan-400">Local data & model management</p>
        <h1 className="mt-2 text-3xl font-semibold text-white">{title}</h1>
        <p className="mt-2 max-w-4xl text-sm text-slate-400">Datasets and trained artifacts remain in local project storage. Results describe recorded splits only; no unseen blind-test data are bundled.</p>
      </header>
      {error && <p role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/5 p-3 text-xs text-rose-200">{error}</p>}
      {mode !== 'analytics' && <DatasetUploader onUpload={upload} busy={busy} />}
      <DatasetBrowser datasets={datasets} selectedId={selectedDatasetId} onSelect={setSelectedDatasetId} detail={detail} />
      {selectedDatasetId && <div className="flex flex-wrap items-center gap-3">
        <button type="button" disabled={busy || !detail?.row_count} onClick={() => void split()} className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 disabled:opacity-40">Create reproducible 80/20 split</button>
        {splitResult && <span className="text-[10px] text-slate-500">{splitResult.train_count} train / {splitResult.test_count} test records · seed {splitResult.seed}</span>}
      </div>}
      {mode !== 'analytics' && <ModelTrainingPanel datasets={datasets} onTrain={train} run={trainingRun} onEvaluate={evaluate} models={models} busy={busy} />}
      <ModelComparisonChart models={comparisons} />
      {selectedModel && <div className="flex flex-wrap items-center gap-3">
        <label className="text-[10px] text-slate-500">Evaluation model
          <select value={selectedModelId} onChange={(event) => setSelectedModelId(event.target.value)} className="ml-2 rounded-lg border border-slate-700 bg-slate-950 p-2 text-xs text-slate-200">{models.map((model) => <option value={model.id} key={model.id}>{model.name} · {model.status}</option>)}</select>
        </label>
      </div>}
      {mode === 'analytics' && selectedModel && selectedDatasetId && <button type="button" disabled={busy} onClick={() => void evaluate(selectedModel.id, selectedDatasetId)} className="rounded-lg border border-cyan-400/30 px-3 py-2 text-xs text-cyan-200 disabled:opacity-40">Evaluate selected model on selected dataset</button>}
      <EvaluationReport model={reportModel} />
      {mode === 'analytics' && <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4"><h2 className="text-sm font-semibold text-slate-100">Recorded evaluation history</h2><ul className="mt-3 space-y-2">{evaluations.map((evaluation) => <li key={evaluation.id || `${evaluation.model_id}-${evaluation.created_at}`} className="flex justify-between rounded-lg bg-slate-950 p-3 text-[10px]"><span className="text-slate-400">{models.find((model) => model.id === evaluation.model_id)?.name || evaluation.model_id}</span><span className="text-slate-300">F1 {Number(evaluation.metrics?.f1_macro || 0).toFixed(3)} · {evaluation.metrics?.sample_count} samples</span></li>)}</ul>{!evaluations.length && <p className="mt-2 text-xs text-slate-500">No evaluations have been recorded.</p>}</section>}
      {mode === 'analytics' && <SystemReliabilityPanel />}
    </div>
  )
}
