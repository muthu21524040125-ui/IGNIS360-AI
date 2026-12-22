import { useState } from 'react'

/**
 * Compare a reproducible priority-per-unit allocation against a human plan.
 */
export function ResourcePlanningPanel({ onPlan, result, busy = false }) {
  const [available, setAvailable] = useState(20)
  const [needs, setNeeds] = useState([
    { task_id: 'fire-line', priority: 8, required_units: 12 },
    { task_id: 'wildlife-check', priority: 5, required_units: 6 },
    { task_id: 'water-drop', priority: 7, required_units: 10 },
  ])
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Resource allocation baseline</h2>
      <p className="mt-1 text-[10px] text-slate-500">Editable demonstration values; not an operational recommendation.</p>
      <label className="mt-3 block text-[10px] text-slate-500">Available abstract resource units<input type="number" min="0" value={available} onChange={(event) => setAvailable(Number(event.target.value))} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-xs text-slate-200" /></label>
      <div className="mt-3 space-y-2">{needs.map((need, index) => <div key={need.task_id} className="grid grid-cols-[1fr_4rem_4rem] items-center gap-2 rounded-lg bg-slate-950 p-2 text-[10px]"><span className="truncate text-slate-400">{need.task_id}</span><input aria-label={`${need.task_id} priority`} type="number" min="0" value={need.priority} onChange={(event) => setNeeds((items) => items.map((item, itemIndex) => itemIndex === index ? { ...item, priority: Number(event.target.value) } : item))} className="w-full rounded border border-slate-700 bg-slate-900 p-1 text-slate-200" /><input aria-label={`${need.task_id} required units`} type="number" min="0" value={need.required_units} onChange={(event) => setNeeds((items) => items.map((item, itemIndex) => itemIndex === index ? { ...item, required_units: Number(event.target.value) } : item))} className="w-full rounded border border-slate-700 bg-slate-900 p-1 text-slate-200" /></div>)}</div>
      <button type="button" disabled={busy} onClick={() => onPlan({ available_units: Number(available), needs })} className="mt-3 rounded-lg border border-cyan-400/30 px-3 py-2 text-xs text-cyan-200 disabled:opacity-40">Calculate baseline plan</button>
      {result && <div className="mt-3 space-y-1 rounded-lg bg-slate-950 p-3 text-[10px]">{result.allocations?.map((allocation) => <p key={allocation.task_id} className="flex justify-between text-slate-400"><span>{allocation.task_id}</span><span>{allocation.allocated_units} / {allocation.unmet_units + allocation.allocated_units} units</span></p>)}<p className="border-t border-slate-800 pt-2 text-slate-500">Remaining {result.remaining_units} units · heuristic baseline</p></div>}
    </section>
  )
}
