/**
 * Displays route candidates without labeling them safe or dispatching resources.
 */
export function EvacuationCorridors({ corridors = [], onPredict, busy = false }) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Evacuation route candidates</h2>
          <p className="mt-1 text-xs text-slate-500">Geometry only; terrain and live fire validation are unavailable.</p>
        </div>
        <button type="button" onClick={() => void onPredict()} disabled={busy} className="rounded-lg border border-emerald-500/30 px-3 py-2 text-xs text-emerald-300 disabled:opacity-50">
          {busy ? 'Calculating…' : 'Generate candidates'}
        </button>
      </div>
      <div className="mt-4 overflow-hidden rounded-xl border border-slate-800 bg-slate-950">
        <svg viewBox="0 0 100 100" className="h-56 w-full" role="img" aria-label="Unvalidated route geometry candidates">
          <rect width="100" height="100" fill="#020617" />
          <circle cx="50" cy="50" r="13" fill="#ef4444" fillOpacity="0.15" stroke="#ef4444" strokeDasharray="2 1" />
          {corridors.map((corridor) => (
            <g key={corridor.id}>
              <line x1={corridor.start_x} y1={corridor.start_y} x2={corridor.end_x} y2={corridor.end_y} stroke="#22c55e" strokeWidth="1.3" strokeDasharray="2 1" />
              <circle cx={corridor.start_x} cy={corridor.start_y} r="1.5" fill="#f8fafc" />
              <circle cx={corridor.end_x} cy={corridor.end_y} r="1.5" fill="#22c55e" />
            </g>
          ))}
        </svg>
      </div>
      <ul className="mt-3 space-y-2">
        {corridors.map((corridor) => (
          <li className="flex flex-wrap justify-between gap-2 rounded-lg bg-slate-950 px-3 py-2 text-[11px]" key={corridor.id}>
            <span className="text-slate-200">{corridor.species_list?.join(', ') || 'Unspecified species'}</span>
            <span className="text-amber-300">{corridor.candidate_status} · conflict {Math.round(corridor.conflict_score * 100)}%</span>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-[10px] leading-relaxed text-amber-300">
        Capacity, congestion, timing, and safety are unknown. These paths must not be used for real animal or human evacuation.
      </p>
    </section>
  )
}
