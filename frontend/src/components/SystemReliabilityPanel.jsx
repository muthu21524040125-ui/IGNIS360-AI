import { useCallback, useEffect, useState } from 'react'
import { getUserFriendlyError } from '../services/api'
import mlService from '../services/mlService'

/**
 * Show local artifact readiness and create/download local database backups.
 */
export function SystemReliabilityPanel() {
  const [readiness, setReadiness] = useState(null)
  const [backups, setBackups] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const refresh = useCallback(async (signal) => {
    try {
      const [health, backupResult] = await Promise.all([
        mlService.getSystemReadiness({ signal }),
        mlService.getDatabaseBackups({ signal }),
      ])
      setReadiness(health)
      setBackups(backupResult.backups || [])
    } catch (requestError) {
      if (!signal?.aborted) setError(getUserFriendlyError(requestError))
    }
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    return () => controller.abort()
  }, [refresh])
  const createBackup = async () => {
    setBusy(true)
    setError('')
    try {
      await mlService.createDatabaseBackup()
      await refresh()
    } catch (requestError) {
      setError(getUserFriendlyError(requestError))
    } finally {
      setBusy(false)
    }
  }
  const downloadBackup = async (backup) => {
    try {
      const blob = await mlService.downloadDatabaseBackup(backup.id)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = backup.file_name
      anchor.click()
      URL.revokeObjectURL(url)
    } catch (requestError) {
      setError(getUserFriendlyError(requestError))
    }
  }
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Resilience & local recovery</h2>
      <p className="mt-1 text-[10px] text-slate-500">A local backup is not an offsite or disaster-recovery copy.</p>
      {error && <p role="alert" className="mt-2 text-xs text-rose-300">{error}</p>}
      {readiness && <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">{[['Datasets', readiness.stored_datasets], ['Registered models', readiness.registered_models], ['Ready models', readiness.ready_models], ['Local weights', readiness.local_weight_files?.length || 0]].map(([label, count]) => <div key={label} className="rounded-lg bg-slate-950 p-3"><span className="text-[9px] text-slate-500">{label}</span><strong className="mt-1 block text-lg text-slate-100">{count}</strong></div>)}</div>}
      <button type="button" disabled={busy || !readiness?.sqlite_backup_available} onClick={() => void createBackup()} className="mt-3 rounded-lg border border-emerald-400/30 px-3 py-2 text-xs text-emerald-200 disabled:opacity-40">{busy ? 'Creating backup…' : 'Create local database backup'}</button>
      <div className="mt-3 space-y-1">{backups.map((backup) => <div key={backup.id} className="flex items-center justify-between gap-2 rounded-lg bg-slate-950 px-3 py-2 text-[10px]"><span className="truncate text-slate-400">{backup.file_name} · {backup.size_bytes} bytes</span><button type="button" onClick={() => void downloadBackup(backup)} className="shrink-0 text-cyan-300">Download</button></div>)}</div>
      <div className="mt-3 rounded-lg border border-amber-500/20 bg-amber-500/5 p-3 text-[10px] leading-relaxed text-amber-200">Training interrupted by a restart is marked failed and must be resubmitted. Existing wildfire state and step checkpoints remain in the database. Keep independent backups outside this machine.</div>
    </section>
  )
}
