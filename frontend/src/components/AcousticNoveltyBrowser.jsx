import { useEffect, useState } from 'react'

/**
 * Browse temporary acoustic feature clusters; source audio is not retained.
 */
export function AcousticNoveltyBrowser({ calls = [] }) {
  const [selected, setSelected] = useState(calls[0]?.id ?? null)
  const event = calls.find((item) => item.id === selected)
  useEffect(() => {
    if (!calls.some((item) => item.id === selected)) setSelected(calls[0]?.id ?? null)
  }, [calls, selected])
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Novel acoustic signatures</h2>
      <p className="mt-1 text-xs text-slate-500">CALL IDs are numerical feature clusters; they do not represent species identities.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-[12rem_1fr]">
        <div className="max-h-64 space-y-1 overflow-auto">
          {calls.map((call) => <button type="button" key={call.id} onClick={() => setSelected(call.id)} className={`w-full rounded-lg px-3 py-2 text-left text-xs ${selected === call.id ? 'bg-violet-400/10 text-violet-200' : 'bg-slate-950 text-slate-400'}`}>{call.call_id}<span className="block text-[10px] opacity-70">{Math.round(call.confidence * 100)}% similarity</span></button>)}
          {!calls.length && <p className="text-xs text-slate-500">No acoustic novelty clusters saved.</p>}
        </div>
        <div className="grid min-h-40 place-items-center rounded-xl border border-slate-800 bg-slate-950 p-3 text-center">
          {event ? (
            <div><p className="text-xs text-slate-300">{event.call_id}{event.is_synthetic && <span className="ml-2 text-amber-300">synthetic</span>}</p><div className="mt-3 flex h-24 items-end gap-px">{(event.spectrogram?.features?.spectrogram || []).slice(0, 60).map((frame, index) => <span className="flex-1 bg-violet-400/60" style={{ height: `${Math.min(100, Math.max(3, ((frame.reduce((sum, item) => sum + item, 0) / Math.max(1, frame.length)) + 12) * 5))}%` }} key={index} />)}</div><p className="mt-3 text-[10px] text-slate-500">Original audio is not stored; playback is unavailable.</p></div>
          ) : <p className="text-xs text-slate-500">Select a call cluster to inspect its feature preview.</p>}
        </div>
      </div>
    </section>
  )
}
