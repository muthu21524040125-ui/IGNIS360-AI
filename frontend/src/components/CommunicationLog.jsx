/**
 * Review the latest simulated coordination events.
 */
export function CommunicationLog({ events = [] }) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Coordination log</h2>
      <div className="mt-3 max-h-56 space-y-2 overflow-auto">
        {events.map((event, index) => <article key={`${event.created_at}-${index}`} className="rounded-lg bg-slate-950 p-2 text-[10px]">
          <div className="flex justify-between gap-2"><strong className="text-slate-300">{event.event_type}</strong><span className="text-slate-600">{event.agent_id || 'system'}</span></div>
          <p className="mt-1 font-mono text-slate-500">{JSON.stringify(event.details)}</p>
        </article>)}
        {!events.length && <p className="text-xs text-slate-500">No coordination events yet.</p>}
      </div>
    </section>
  )
}
