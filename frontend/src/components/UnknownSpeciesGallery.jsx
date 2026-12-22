import { useEffect, useState } from 'react'

/**
 * Novelty clusters and a human research-suggestion form.
 */
export function UnknownSpeciesGallery({ items = [], onLabel, busy = false }) {
  const [selectedId, setSelectedId] = useState(items[0]?.id ?? null)
  const [proposedTaxon, setProposedTaxon] = useState('')
  const [note, setNote] = useState('')
  const selected = items.find((item) => item.id === selectedId)

  useEffect(() => {
    if (!items.some((item) => item.id === selectedId)) {
      setSelectedId(items[0]?.id ?? null)
    }
  }, [items, selectedId])

  const submit = async (event) => {
    event.preventDefault()
    if (!selected || !proposedTaxon.trim() || !note.trim()) return
    await onLabel(selected.id, { proposed_taxon: proposedTaxon, note })
    setProposedTaxon('')
    setNote('')
  }

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Novelty clusters</h2>
      <p className="mt-1 text-xs text-slate-500">Temporary IDs are not new-species identifications.</p>
      <div className="mt-3 grid gap-2">
        {items.map((item) => (
          <button type="button" onClick={() => setSelectedId(item.id)} className={`rounded-lg border p-3 text-left ${selectedId === item.id ? 'border-violet-400/50 bg-violet-400/5' : 'border-slate-800 bg-slate-950'}`} key={item.id}>
            <div className="flex items-center justify-between gap-2 text-xs">
              <strong className="text-slate-200">{item.temporary_name}</strong>
              <span className="text-slate-400">{Math.round(item.confidence * 100)}% novelty score</span>
            </div>
            <span className="mt-1 block text-[10px] text-slate-500">{item.observations_count} observation(s){item.is_synthetic ? ' · synthetic' : ''}</span>
            {item.proposed_taxon && <span className="mt-1 block text-[10px] text-amber-300">Research suggestion: {item.proposed_taxon}</span>}
          </button>
        ))}
        {!items.length && <p className="rounded-lg bg-slate-950 p-4 text-xs text-slate-500">No novelty clusters are stored. Image embeddings require a configured pretrained CNN.</p>}
      </div>
      {selected && (
        <form className="mt-4 space-y-2 border-t border-slate-800 pt-4" onSubmit={submit}>
          <label className="block text-[10px] text-slate-500">Optional research suggestion
            <input className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200" value={proposedTaxon} onChange={(event) => setProposedTaxon(event.target.value)} />
          </label>
          <label className="block text-[10px] text-slate-500">Evidence note
            <textarea className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200" rows="2" value={note} onChange={(event) => setNote(event.target.value)} />
          </label>
          <button type="submit" disabled={busy || !proposedTaxon.trim() || !note.trim()} className="rounded-lg border border-violet-400/30 px-3 py-2 text-[10px] text-violet-200 disabled:opacity-40">Save unverified suggestion</button>
        </form>
      )}
    </section>
  )
}
