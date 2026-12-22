/**
 * Brush controls for selecting model cells and spending abstract resource units.
 */
export function SuppressionTools({
  selectionEnabled,
  onToggleSelection,
  selectedCount,
  effectiveness,
  onEffectivenessChange,
  resourcesAvailable,
  onDeploy,
  disabled = false,
}) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Suppression tools</h2>
          <p className="mt-1 text-xs text-slate-500">Resources are abstract model units.</p>
        </div>
        <span className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-300">
          Available <strong className="ml-1 font-mono text-slate-100">{resourcesAvailable.toFixed(1)}</strong>
        </span>
      </div>
      <div className="mt-4 grid gap-3">
        <button
          type="button"
          onClick={onToggleSelection}
          disabled={disabled}
          aria-pressed={selectionEnabled}
          className={`rounded-lg border px-3 py-2 text-xs font-medium transition disabled:opacity-50 ${
            selectionEnabled
              ? 'border-sky-400/50 bg-sky-400/10 text-sky-200'
              : 'border-slate-700 text-slate-300 hover:border-slate-500'
          }`}
        >
          {selectionEnabled ? 'Finish selecting zone' : 'Select suppression zone'}
        </button>
        <label className="text-xs text-slate-400">
          <span className="mb-2 flex justify-between">
            <span>Suppression effectiveness</span>
            <span className="font-mono text-slate-300">{Math.round(effectiveness * 100)}%</span>
          </span>
          <input
            className="w-full accent-sky-400"
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={effectiveness}
            onChange={(event) => onEffectivenessChange(Number(event.target.value))}
          />
        </label>
        <button
          type="button"
          onClick={() => void onDeploy()}
          disabled={disabled || selectedCount === 0}
          className="rounded-lg bg-sky-500 px-3 py-2 text-xs font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Deploy to {selectedCount} selected {selectedCount === 1 ? 'cell' : 'cells'}
        </button>
        <p className="text-[11px] text-slate-500">
          Cells can be brushed on the grid. Suppression outcomes are stochastic and resource-limited.
        </p>
      </div>
    </section>
  )
}
