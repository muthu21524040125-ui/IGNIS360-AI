/**
 * Select datasets and inspect their metadata or a tabular preview.
 */
export function DatasetBrowser({ datasets = [], selectedId, onSelect, detail }) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-center justify-between"><h2 className="text-sm font-semibold text-slate-100">Dataset library</h2><span className="text-[10px] text-slate-500">{datasets.length} datasets</span></div>
      <div className="mt-3 grid gap-2 md:grid-cols-[16rem_1fr]">
        <div className="max-h-72 space-y-1 overflow-auto">
          {datasets.map((dataset) => <button type="button" onClick={() => onSelect(dataset.id)} key={dataset.id} className={`w-full rounded-lg p-3 text-left ${selectedId === dataset.id ? 'border border-cyan-400/30 bg-cyan-400/5' : 'bg-slate-950'}`}><strong className="block truncate text-xs text-slate-200">{dataset.name}</strong><span className="mt-1 block text-[10px] text-slate-500">{dataset.data_type} · {dataset.row_count ?? '—'} rows</span></button>)}
          {!datasets.length && <p className="p-3 text-xs text-slate-500">Import a local dataset to begin.</p>}
        </div>
        <div className="min-w-0 overflow-auto rounded-xl bg-slate-950 p-3">
          {detail ? <>
            <div className="flex flex-wrap gap-3 text-[10px] text-slate-500"><span>{detail.file_size_bytes} bytes</span><span>{detail.columns?.length || 0} columns</span><span>{detail.status}</span></div>
            <p className="mt-2 text-xs text-slate-400">{detail.notes || 'Dataset ready for preview and analysis.'}</p>
            {detail.preview?.preview?.length > 0 && <div className="mt-3 overflow-auto"><table className="min-w-full text-left text-[10px]"><thead><tr>{detail.preview.columns.map((column) => <th className="whitespace-nowrap border-b border-slate-800 px-2 py-2 text-slate-500" key={column}>{column}</th>)}</tr></thead><tbody>{detail.preview.preview.slice(0, 10).map((row, index) => <tr key={index}>{detail.preview.columns.map((column) => <td className="max-w-40 truncate border-b border-slate-900 px-2 py-2 text-slate-400" key={column}>{row[column]}</td>)}</tr>)}</tbody></table></div>}
          </> : <p className="text-xs text-slate-500">Select a dataset to inspect metadata and preview.</p>}
        </div>
      </div>
    </section>
  )
}
