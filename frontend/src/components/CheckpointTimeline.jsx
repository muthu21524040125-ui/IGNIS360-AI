export function CheckpointTimeline({ checkpoints = [], loading, activeCheckpoint, onLoad }) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Blind-set checkpoints</h2>
          <p className="mt-1 text-[10px] text-slate-500">Only records available by each declared checkpoint are exposed.</p>
        </div>
        {loading && <span className="text-[10px] text-cyan-200">Loading…</span>}
      </div>
      <div className="mt-3 space-y-2">
        {checkpoints.map((checkpoint) => (
          <div key={checkpoint.checkpoint} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-950 p-3">
            <div>
              <p className="text-xs font-medium text-slate-200">Checkpoint {checkpoint.checkpoint}</p>
              <p className="mt-1 text-[10px] text-slate-500">Step {checkpoint.step}{checkpoint.timestamp ? ` · ${checkpoint.timestamp}` : ''}</p>
            </div>
            <button type="button" disabled={loading} onClick={() => onLoad(checkpoint.checkpoint)} className="rounded-lg border border-cyan-400/30 px-3 py-2 text-[10px] text-cyan-100 disabled:opacity-40">
              {activeCheckpoint === checkpoint.checkpoint ? 'Loaded' : 'Load checkpoint'}
            </button>
          </div>
        ))}
        {!checkpoints.length && <p className="rounded-lg bg-slate-950 p-3 text-xs text-slate-500">No checkpoint timing metadata is available.</p>}
      </div>
      <p className="mt-3 text-[10px] text-amber-200/80">Blind-set ground truth is withheld; this view does not report predictive accuracy.</p>
    </section>
  )
}
