import { useCallback, useState } from 'react'
import { Activity, AudioLines, Radio } from 'lucide-react'
import { AcousticAnalyzer } from '../components/AcousticAnalyzer'
import { useWildtraceData } from '../hooks/useWildtraceData'
import { getUserFriendlyError } from '../services/api'
import wildtraceService from '../services/wildtraceService'

/**
 * Upload and review WILDTRACE acoustic feature events.
 */
export default function AcousticIntelligence() {
  const data = useWildtraceData()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [selectedEvent, setSelectedEvent] = useState(null)

  const analyze = useCallback(async (file, location) => {
    setBusy(true)
    setError('')
    try {
      const result = await wildtraceService.analyzeAcoustic(file, location)
      setSelectedEvent(result)
      await data.refresh()
      return result
    } catch (requestError) {
      setError(getUserFriendlyError(requestError))
      throw requestError
    } finally {
      setBusy(false)
    }
  }, [data.refresh])

  const calls = data.acousticEvents.filter((event) => event.species_call)
  return (
    <div className="mx-auto max-w-[1500px] space-y-5 pb-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-sky-400"><AudioLines className="h-4 w-4" /> WILDTRACE · Bioacoustics</p>
          <h1 className="mt-2 text-3xl font-semibold text-white">Acoustic Intelligence</h1>
          <p className="mt-2 max-w-3xl text-sm text-slate-400">Extracts MFCC and spectral features from PCM WAV. Species calls remain unclassified until a validated local call library is configured.</p>
        </div>
        <span className="flex items-center gap-2 text-xs text-slate-500"><Radio className={data.socketStatus === 'connected' ? 'h-4 w-4 text-emerald-400' : 'h-4 w-4'} />Live {data.socketStatus}</span>
      </header>

      {(error || data.error) && <p role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/5 p-3 text-xs text-rose-200">{error || data.error}</p>}

      <div className="grid items-start gap-5 xl:grid-cols-[20rem_minmax(0,1fr)_18rem]">
        <AcousticAnalyzer onAnalyze={analyze} busy={busy} />
        <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <h2 className="text-sm font-semibold text-slate-100">Feature view & detections</h2>
          <p className="mt-1 text-xs text-slate-500">Values are signal features, not a calibrated species classifier.</p>
          {selectedEvent ? (
            <div className="mt-4">
              <div className="flex h-64 items-end gap-px overflow-hidden rounded-xl border border-slate-800 bg-slate-950 p-2">
                {(selectedEvent.features?.spectrogram || []).map((frame, frameIndex) => (
                  <div className="flex h-full flex-1 items-end gap-px" key={frameIndex}>
                    {frame.map((value, binIndex) => <span className="w-full rounded-sm bg-sky-400/70" style={{ height: `${Math.min(100, Math.max(2, (value + 12) * 5))}%`, opacity: Math.min(1, Math.max(0.1, (value + 60) / 60)) }} key={binIndex} />)}
                  </div>
                ))}
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-lg bg-slate-950 p-3"><dt className="text-slate-500">Spectral centroid</dt><dd className="mt-1 text-slate-100">{selectedEvent.features?.spectral_centroid_hz?.toFixed(0) || '—'} Hz</dd></div>
                <div className="rounded-lg bg-slate-950 p-3"><dt className="text-slate-500">Zero crossing rate</dt><dd className="mt-1 text-slate-100">{selectedEvent.features?.zero_crossing_rate?.toFixed(3) || '—'}</dd></div>
                <div className="rounded-lg bg-slate-950 p-3"><dt className="text-slate-500">Duration</dt><dd className="mt-1 text-slate-100">{selectedEvent.features?.duration_seconds?.toFixed(2) || '—'} sec</dd></div>
                <div className="rounded-lg bg-slate-950 p-3"><dt className="text-slate-500">Call result</dt><dd className="mt-1 text-slate-100">{selectedEvent.species_call || 'Unclassified'}</dd></div>
              </dl>
            </div>
          ) : <div className="mt-4 grid h-64 place-items-center rounded-xl border border-dashed border-slate-800 text-xs text-slate-500">Analyze a PCM WAV recording to view extracted features.</div>}
        </section>
        <aside className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center gap-2"><Activity className="h-4 w-4 text-sky-400" /><h2 className="text-sm font-semibold text-slate-100">Call library matches</h2></div>
          <p className="mt-2 text-xs leading-relaxed text-slate-500">A local library can be supplied with WILDTRACE_ACOUSTIC_LIBRARY. No reference calls are bundled.</p>
          <div className="mt-4 space-y-2">
            {calls.map((event) => <button type="button" onClick={() => setSelectedEvent(event)} key={event.id} className="w-full rounded-lg bg-slate-950 p-3 text-left text-xs text-slate-300">{event.species_call}<span className="mt-1 block text-[10px] text-slate-500">{Math.round((event.confidence || 0) * 100)}% · {new Date(event.timestamp).toLocaleString()}</span></button>)}
            {!calls.length && <p className="text-xs text-slate-500">No identified calls. Events without a library match remain unclassified.</p>}
          </div>
        </aside>
      </div>

      <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
        <h2 className="text-sm font-semibold text-slate-100">Acoustic event timeline</h2>
        <div className="mt-3 space-y-2">
          {data.acousticEvents.slice(0, 50).map((event) => (
            <button type="button" onClick={() => setSelectedEvent(event)} className="grid w-full grid-cols-[auto_1fr_auto] items-center gap-3 rounded-lg bg-slate-950 px-3 py-2 text-left text-xs" key={event.id}>
              <span className={`h-2 w-2 rounded-full ${event.distress_candidate_score > 0.7 ? 'bg-amber-400' : 'bg-sky-400'}`} />
              <span className="text-slate-300">{event.species_call || event.event_type || 'Unclassified acoustic event'}{event.is_synthetic ? ' · synthetic' : ''}</span>
              <time className="text-[10px] text-slate-500">{new Date(event.timestamp).toLocaleString()}</time>
            </button>
          ))}
          {!data.acousticEvents.length && <p className="text-xs text-slate-500">No acoustic events saved.</p>}
        </div>
      </section>
    </div>
  )
}
