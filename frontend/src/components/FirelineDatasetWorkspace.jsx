import { useCallback, useEffect, useMemo, useState } from 'react'
import { getUserFriendlyError } from '../services/api'
import datasetService from '../services/datasetService'
import { CheckpointTimeline } from './CheckpointTimeline'
import { ConflictReview } from './ConflictReview'
import { CoverageHeatmap } from './CoverageHeatmap'
import { DataQualityPanel } from './DataQualityPanel'

const RESOURCES = [
  'metadata',
  'terrain',
  'weather',
  'fire_grid',
  'observations',
  'agents',
  'ground_truth',
]

function StatusBadge({ status }) {
  const styles = status === 'ready'
    ? 'border-emerald-400/20 bg-emerald-400/5 text-emerald-200'
    : status === 'missing' || status === 'invalid'
      ? 'border-rose-400/20 bg-rose-400/5 text-rose-200'
      : 'border-amber-400/20 bg-amber-400/5 text-amber-200'
  return <span className={`rounded-full border px-2 py-1 text-[10px] ${styles}`}>{status}</span>
}

export default function FirelineDatasetWorkspace() {
  const [datasets, setDatasets] = useState([])
  const [datasetRoot, setDatasetRoot] = useState('')
  const [selectedId, setSelectedId] = useState('CAL01')
  const [metadata, setMetadata] = useState(null)
  const [quality, setQuality] = useState(null)
  const [coverage, setCoverage] = useState(null)
  const [conflicts, setConflicts] = useState([])
  const [checkpoints, setCheckpoints] = useState([])
  const [activeCheckpoint, setActiveCheckpoint] = useState(null)
  const [checkpointPreview, setCheckpointPreview] = useState(null)
  const [resource, setResource] = useState('metadata')
  const [files, setFiles] = useState([])
  const [exportResource, setExportResource] = useState('observations')
  const [exportFormat, setExportFormat] = useState('csv')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const selected = useMemo(
    () => datasets.find((dataset) => dataset.name === selectedId),
    [datasets, selectedId],
  )

  const refreshList = useCallback(async (signal) => {
    const result = await datasetService.listFirelineDatasets({ signal })
    setDatasets(result.datasets || [])
    setDatasetRoot(result.dataset_root || '')
    return result.datasets || []
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    refreshList(controller.signal).catch((requestError) => {
      if (!controller.signal.aborted) setError(getUserFriendlyError(requestError))
    })
    return () => controller.abort()
  }, [refreshList])

  const refreshDetails = useCallback(async (signal, checkpointOverride) => {
    const item = datasets.find((dataset) => dataset.name === selectedId)
    if (item?.status === 'missing' || !item?.available) {
      setMetadata(null)
      setQuality(null)
      setCoverage(null)
      setConflicts([])
      setCheckpoints([])
      setCheckpointPreview(null)
      return
    }
    setLoading(true)
    setError('')
    const [metadataResult, checkpointResult] = await Promise.allSettled([
      datasetService.getFirelineMetadata(selectedId, { signal }),
      datasetService.getDatasetCheckpoints(selectedId, { signal }),
    ])
    if (signal?.aborted) return
    const availableCheckpoints = checkpointResult.status === 'fulfilled'
      ? checkpointResult.value.checkpoints || []
      : []
    const checkpointNum = selectedId.toUpperCase().startsWith('BLIND')
      ? activeCheckpoint ?? checkpointOverride ?? availableCheckpoints[0]?.checkpoint
      : undefined
    const reportResults = checkpointNum == null && selectedId.toUpperCase().startsWith('BLIND')
      ? []
      : await Promise.allSettled([
        datasetService.getDataQuality(selectedId, checkpointNum, { signal }),
        datasetService.getDataCoverage(selectedId, undefined, checkpointNum, { signal }),
        datasetService.getDataConflicts(selectedId, checkpointNum, { signal }),
      ])
    if (signal?.aborted) return
    const [qualityResult, coverageResult, conflictResult] = reportResults
    setMetadata(metadataResult.status === 'fulfilled' ? metadataResult.value : null)
    setQuality(qualityResult?.status === 'fulfilled' ? qualityResult.value : null)
    setCoverage(coverageResult?.status === 'fulfilled' ? coverageResult.value : null)
    setConflicts(conflictResult?.status === 'fulfilled' ? conflictResult.value.items || [] : [])
    setCheckpoints(availableCheckpoints)
    const failure = [metadataResult, checkpointResult, ...reportResults].find((result) => result.status === 'rejected')
    if (failure) setError(getUserFriendlyError(failure.reason))
    setLoading(false)
  }, [activeCheckpoint, datasets, selectedId])

  useEffect(() => {
    const controller = new AbortController()
    void refreshDetails(controller.signal)
    return () => controller.abort()
  }, [refreshDetails])

  const refreshAll = useCallback(async (checkpointOverride) => {
    const updated = await refreshList()
    const current = updated.find((dataset) => dataset.name === selectedId)
    if (current?.available) await refreshDetails(undefined, checkpointOverride)
  }, [refreshDetails, refreshList, selectedId])

  const runAction = useCallback(async (action, successMessage) => {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const result = await action()
      if (successMessage) setNotice(successMessage)
      await refreshAll(result?.checkpoint)
      return result
    } catch (requestError) {
      setError(getUserFriendlyError(requestError))
      return undefined
    } finally {
      setBusy(false)
    }
  }, [refreshAll])

  const upload = () => runAction(
    () => datasetService.uploadFirelineFiles(selectedId, resource, files),
    `Uploaded ${files.length} file${files.length === 1 ? '' : 's'} to ${selectedId}/${resource}.`,
  ).then((result) => {
    if (result) setFiles([])
  })

  const validate = () => runAction(
    async () => {
      const result = await datasetService.validateFirelineDataset(selectedId)
      setNotice(`Validation status: ${result.status}.`)
      return result
    },
  )

  const preprocess = () => runAction(
    async () => {
      const result = await datasetService.preprocessFirelineDataset(selectedId)
      setNotice(`Persisted ${Object.values(result.persisted_records || {}).reduce((sum, value) => sum + value, 0)} source records.`)
      return result
    },
  )

  const loadCheckpoint = (checkpointNum) => runAction(async () => {
    const loaded = await datasetService.loadBlindCheckpoint(selectedId, checkpointNum)
    const preview = await datasetService.getCheckpointObservations(selectedId, checkpointNum)
    setActiveCheckpoint(checkpointNum)
    setCheckpointPreview(preview)
    setNotice(`Loaded checkpoint ${checkpointNum} at step ${loaded.checkpoint_step}; ${preview.items?.length || 0} causally available observations shown.`)
    return loaded
  })

  const downloadExport = async () => {
    setBusy(true)
    setError('')
    try {
      const blob = await datasetService.exportFirelineDataset(
        selectedId,
        exportResource,
        exportFormat,
        activeCheckpoint,
      )
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `${selectedId}-${exportResource}${checkpointView && activeCheckpoint != null ? `-checkpoint-${activeCheckpoint}` : ''}.${exportFormat}`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
      setNotice(`Exported ${exportResource} as ${exportFormat}.`)
    } catch (requestError) {
      setError(getUserFriendlyError(requestError))
    } finally {
      setBusy(false)
    }
  }

  const inventory = metadata?.inventory || {}
  const selectedExists = Boolean(selected?.available)
  const checkpointView = selectedId.toUpperCase().startsWith('BLIND')

  return (
    <section className="space-y-4 rounded-3xl border border-cyan-400/15 bg-slate-950/60 p-4 sm:p-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-cyan-300">Fireline data integration</p>
          <h2 className="mt-2 text-xl font-semibold text-slate-100">CAL01 · BLIND01 · BLIND02</h2>
          <p className="mt-1 max-w-3xl text-xs text-slate-400">Format-aware ingestion, quality review, sensor coverage, and causal checkpoint access. No missing observations or ground truth are synthesized.</p>
        </div>
        <button type="button" disabled={loading} onClick={() => void refreshAll()} className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 disabled:opacity-40">Refresh</button>
      </header>

      <p role="note" className="rounded-xl border border-amber-400/20 bg-amber-400/5 p-3 text-[10px] leading-relaxed text-amber-100/80">
        Data remain on this machine. The backend currently has no authentication system; do not expose its API to untrusted networks.
      </p>

      {error && <p role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/5 p-3 text-xs text-rose-200">{error}</p>}
      {notice && <p role="status" className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3 text-xs text-emerald-200">{notice}</p>}

      <div className="grid gap-3 lg:grid-cols-[minmax(0,1.3fr)_minmax(18rem,0.7fr)]">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="text-[10px] font-medium uppercase tracking-wide text-slate-400">
              Fireline dataset
              <select value={selectedId} onChange={(event) => {
                setSelectedId(event.target.value)
                setActiveCheckpoint(null)
                setCheckpointPreview(null)
              }} className="ml-3 min-w-36 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs normal-case tracking-normal text-slate-200">
                {datasets.map((dataset) => <option value={dataset.name} key={dataset.name}>{dataset.name} · {dataset.status}</option>)}
                {!datasets.some((dataset) => dataset.name === selectedId) && <option value={selectedId}>{selectedId}</option>}
              </select>
            </label>
            <StatusBadge status={selected?.status || 'unknown'} />
          </div>
          <p className="mt-3 break-all text-[10px] text-slate-500">Configured root: {datasetRoot || 'not configured'}</p>
          {selected?.error && <p className="mt-2 text-xs text-rose-200">{selected.error}</p>}
          {metadata && <div className="mt-3 grid gap-2 sm:grid-cols-3">
            <div className="rounded-lg bg-slate-950 p-3"><p className="text-[10px] text-slate-500">Dataset status</p><p className="mt-1 text-xs text-slate-200">{metadata.status}</p></div>
            <div className="rounded-lg bg-slate-950 p-3"><p className="text-[10px] text-slate-500">Metadata keys</p><p className="mt-1 text-xs text-slate-200">{Object.keys(metadata.metadata || {}).length}</p></div>
            <div className="rounded-lg bg-slate-950 p-3"><p className="text-[10px] text-slate-500">Missing resources</p><p className="mt-1 truncate text-xs text-slate-200">{metadata.missing_resources?.join(', ') || 'None reported'}</p></div>
          </div>}
          {metadata && <div className="mt-3 flex flex-wrap gap-2">{Object.entries(inventory).map(([name, paths]) => <span key={name} className="rounded-full bg-slate-800 px-2 py-1 text-[10px] text-slate-400">{name}: {paths.length} files</span>)}</div>}
          {!selectedExists && <div className="mt-4 rounded-xl border border-amber-400/20 bg-amber-400/5 p-3 text-xs text-amber-100/80">
            This dataset directory is not available. Add the provided Fireline files below or configure `FIRELINE_DATASET_DIR`; synthetic substitutes are intentionally not generated.
          </div>}
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <h3 className="text-sm font-semibold text-slate-100">Add Fireline files</h3>
          <p className="mt-1 text-[10px] text-slate-500">CSV, JSON/JSONL, and Parquet · max 25 MB per data file, 2 MB for metadata</p>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            <label className="text-[10px] text-slate-400">Dataset ID
              <input value={selectedId} onChange={(event) => setSelectedId(event.target.value.trim())} maxLength={64} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200" />
            </label>
            <label className="text-[10px] text-slate-400">Resource folder
              <select value={resource} onChange={(event) => setResource(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200">
                {RESOURCES.map((name) => <option value={name} key={name}>{name}</option>)}
              </select>
            </label>
          </div>
          <input type="file" multiple accept=".csv,.json,.jsonl,.ndjson,.parquet,.pq" onChange={(event) => setFiles(Array.from(event.target.files || []))} className="mt-3 w-full text-[10px] text-slate-400 file:mr-2 file:rounded-lg file:border-0 file:bg-slate-800 file:px-3 file:py-2 file:text-[10px] file:text-slate-200" />
          <button type="button" disabled={busy || !files.length || !selectedId} onClick={() => void upload()} className="mt-3 rounded-lg bg-cyan-400/10 px-3 py-2 text-xs text-cyan-100 disabled:opacity-40">{busy ? 'Working…' : `Upload ${files.length || ''} file${files.length === 1 ? '' : 's'}`}</button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button type="button" disabled={busy || !selectedExists} onClick={() => void validate()} className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 disabled:opacity-40">Validate files</button>
        <button type="button" disabled={busy || !metadata} onClick={() => void preprocess()} className="rounded-lg border border-cyan-400/30 px-3 py-2 text-xs text-cyan-100 disabled:opacity-40">Preprocess & persist</button>
        <label className="ml-auto flex items-center gap-2 text-[10px] text-slate-500">
          Export
          <select value={exportResource} onChange={(event) => setExportResource(event.target.value)} className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-2 text-xs text-slate-300">
            {RESOURCES.filter((name) => name !== 'metadata' && (inventory[name]?.length || selected?.status === 'missing')).map((name) => <option key={name} value={name}>{name}</option>)}
          </select>
          <select value={exportFormat} onChange={(event) => setExportFormat(event.target.value)} className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-2 text-xs text-slate-300">
            <option value="csv">CSV</option><option value="json">JSON</option><option value="jsonl">JSONL</option><option value="parquet">Parquet</option>
          </select>
          <button type="button" disabled={busy || !selectedExists || (checkpointView && activeCheckpoint == null)} onClick={() => void downloadExport()} className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 disabled:opacity-40">Download</button>
        </label>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <DataQualityPanel report={quality} />
        <CoverageHeatmap coverage={coverage} />
      </div>
      {checkpointView && <CheckpointTimeline checkpoints={checkpoints} loading={busy} activeCheckpoint={activeCheckpoint} onLoad={loadCheckpoint} />}
      {checkpointPreview && <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
        <h3 className="text-sm font-semibold text-slate-100">Causally available observation preview</h3>
        <p className="mt-1 text-[10px] text-slate-500">Checkpoint {checkpointPreview.checkpoint} · step {checkpointPreview.checkpoint_step} · {checkpointPreview.items?.length || 0} records shown</p>
        <div className="mt-3 max-h-56 overflow-auto">
          <pre className="whitespace-pre-wrap break-words text-[10px] text-slate-400">{JSON.stringify(checkpointPreview.items?.slice(0, 20) || [], null, 2)}</pre>
        </div>
      </section>}
      <ConflictReview conflicts={conflicts} />
    </section>
  )
}
