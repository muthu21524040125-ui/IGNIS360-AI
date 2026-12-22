import { useState } from 'react'

/**
 * Upload PCM WAV audio and display feature and call-library results.
 */
export function AcousticAnalyzer({ onAnalyze, busy = false }) {
  const [file, setFile] = useState(null)
  const [location, setLocation] = useState({ x: 50, y: 50 })
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  const submit = async (event) => {
    event.preventDefault()
    if (!file) return
    setError('')
    try {
      setResult(await onAnalyze(file, location))
    } catch (requestError) {
      setError(requestError.message || 'Audio analysis failed.')
    }
  }

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Acoustic analyzer</h2>
      <p className="mt-1 text-xs text-slate-500">PCM WAV feature extraction; species calls require a local validated library.</p>
      <form className="mt-4 space-y-3" onSubmit={submit}>
        <label className="block cursor-pointer rounded-xl border border-dashed border-slate-700 bg-slate-950 p-4 text-center text-xs text-slate-400 hover:border-sky-500/60">
          {file ? file.name : 'Choose a WAV recording'}
          <input className="sr-only" type="file" accept="audio/wav,.wav" onChange={(event) => setFile(event.target.files?.[0] || null)} />
        </label>
        <div className="grid grid-cols-2 gap-3">
          {['x', 'y'].map((axis) => (
            <label className="text-[11px] text-slate-500" key={axis}>Location {axis.toUpperCase()}
              <input className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-2 py-2 text-sm text-slate-100" type="number" value={location[axis]} onChange={(event) => setLocation((current) => ({ ...current, [axis]: Number(event.target.value) }))} />
            </label>
          ))}
        </div>
        <button type="submit" disabled={!file || busy} className="w-full rounded-lg bg-sky-500 px-3 py-2 text-xs font-semibold text-slate-950 disabled:opacity-50">
          {busy ? 'Extracting features…' : 'Analyze and save event'}
        </button>
      </form>
      {error && <p role="alert" className="mt-3 text-xs text-rose-300">{error}</p>}
      {result && (
        <div className="mt-4 space-y-3">
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="rounded-lg bg-slate-950 p-3"><span className="text-slate-500">Species call</span><p className="mt-1 text-slate-100">{result.species_call || 'Unclassified'}</p></div>
            <div className="rounded-lg bg-slate-950 p-3"><span className="text-slate-500">Call confidence</span><p className="mt-1 text-slate-100">{result.confidence == null ? 'Unavailable' : `${Math.round(result.confidence * 100)}%`}</p></div>
          </div>
          <div className="overflow-hidden rounded-lg border border-slate-800 bg-slate-950">
            <p className="px-3 pt-2 text-[10px] text-slate-500">Log-mel feature preview · not a calibrated spectrogram</p>
            <div className="flex h-24 items-end gap-px px-2 pb-2 pt-1">
              {(result.features?.spectrogram || []).map((frame, index) => {
                const mean = frame.reduce((total, value) => total + value, 0) / Math.max(1, frame.length)
                const height = Math.max(4, Math.min(100, (mean + 12) * 5))
                return <span className="flex-1 rounded-t-sm bg-sky-400/70" style={{ height: `${height}%` }} key={index} />
              })}
            </div>
          </div>
          <div className="flex items-center justify-between rounded-lg bg-slate-950 p-3 text-xs">
            <span className="text-slate-400">Distress signal</span>
            <span className="text-amber-300">Unvalidated candidate · {Math.round(result.distress_candidate_score * 100)}%</span>
          </div>
          <p className="text-[10px] text-slate-500">
            Feature-based distress score is a review prompt, not a confirmed distress call. Saved at {new Date(result.timestamp).toLocaleString()}.
          </p>
        </div>
      )}
    </section>
  )
}
