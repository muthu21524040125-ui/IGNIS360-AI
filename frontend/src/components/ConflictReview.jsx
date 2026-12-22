export function ConflictReview({ conflicts = [] }) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-slate-100">Sensor conflicts</h2>
        <span className="text-[10px] text-slate-500">{conflicts.length} shown</span>
      </div>
      <p className="mt-1 text-[10px] text-slate-500">Conflicting readings are surfaced for review and are never automatically reconciled.</p>
      <div className="mt-3 max-h-72 space-y-2 overflow-auto">
        {conflicts.map((item) => (
          <article key={item.id ?? `${item.step}-${item.row}-${item.col}-${item.field}`} className="rounded-xl bg-slate-950 p-3">
            <div className="flex flex-wrap justify-between gap-2">
              <p className="text-xs font-medium text-slate-200">{item.field} · step {item.step ?? '—'} · cell ({item.row ?? '—'}, {item.col ?? '—'})</p>
              <span className="text-[10px] text-amber-200">severity {Number(item.severity || 0).toFixed(2)}</span>
            </div>
            <p className="mt-2 text-[10px] text-slate-400">
              {(item.details?.readings || []).map((reading) => `${reading.sensor_id || 'unknown sensor'}: ${reading.value}`).join(' · ') || 'Review the source records and timestamps.'}
            </p>
          </article>
        ))}
        {!conflicts.length && <p className="rounded-lg bg-slate-950 p-3 text-xs text-slate-500">No recorded conflicts. Run validation to refresh this report.</p>}
      </div>
    </section>
  )
}
