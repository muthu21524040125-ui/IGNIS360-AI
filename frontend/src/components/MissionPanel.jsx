import { useState } from 'react'

/**
 * Create a simulated mission and advance a deterministic movement tick.
 */
export function MissionPanel({ tasks = [], onDispatch, onAdvance, onComplete, onSuppress, busy = false }) {
  const [kind, setKind] = useState('firefighter')
  const [row, setRow] = useState(10)
  const [col, setCol] = useState(10)
  const [notes, setNotes] = useState('')
  const submit = (event) => {
    event.preventDefault()
    void onDispatch({ kind, target: [Number(row), Number(col)], notes })
  }
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Mission assignment</h2>
      <form className="mt-3 space-y-3" onSubmit={submit}>
        <label className="block text-[10px] text-slate-500">Virtual agent type
          <select className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-xs text-slate-200" value={kind} onChange={(event) => setKind(event.target.value)}><option value="firefighter">Firefighter</option><option value="drone">Drone</option><option value="rescue">Rescue vehicle</option></select>
        </label>
        <div className="grid grid-cols-2 gap-2">
          <label className="text-[10px] text-slate-500">Grid row<input type="number" min="0" max="19" value={row} onChange={(event) => setRow(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-xs text-slate-200" /></label>
          <label className="text-[10px] text-slate-500">Grid column<input type="number" min="0" max="19" value={col} onChange={(event) => setCol(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-xs text-slate-200" /></label>
        </div>
        <label className="block text-[10px] text-slate-500">Mission note<input value={notes} onChange={(event) => setNotes(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-xs text-slate-200" /></label>
        <button disabled={busy} className="w-full rounded-lg bg-amber-500/10 px-3 py-2 text-xs text-amber-200 disabled:opacity-50">Assign virtual task</button>
      </form>
      <button type="button" disabled={busy} onClick={onAdvance} className="mt-3 w-full rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 disabled:opacity-50">Advance simulation one step</button>
      <div className="mt-4 max-h-56 space-y-2 overflow-auto">
        {tasks.map((task) => <div key={task.id} className="rounded-lg bg-slate-950 p-3 text-[10px]">
          <div className="flex items-center justify-between"><strong className="text-slate-300">{task.kind}</strong><span className="text-slate-500">{task.status}</span></div>
          <p className="mt-1 text-slate-500">Target [{task.target.join(', ')}] · {task.assigned_agent_id || 'unassigned'}</p>
          {task.status === 'arrived' && <button type="button" onClick={() => onComplete(task.id)} className="mt-2 text-emerald-300">Complete task</button>}
          {task.status === 'arrived' && task.kind === 'firefighter' && <button type="button" onClick={() => onSuppress(task.id)} className="ml-3 mt-2 text-orange-300">Suppress fire cell</button>}
        </div>)}
        {!tasks.length && <p className="text-[10px] text-slate-500">No missions recorded.</p>}
      </div>
    </section>
  )
}
