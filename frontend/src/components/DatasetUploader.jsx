import { useState } from 'react'

/**
 * Import bounded local data files without sending them to third parties.
 */
export function DatasetUploader({ onUpload, busy = false }) {
  const [dataType, setDataType] = useState('tabular')
  const [file, setFile] = useState(null)
  const [dragging, setDragging] = useState(false)
  const submit = (event) => {
    event.preventDefault()
    if (file) void onUpload(file, dataType)
  }
  return (
    <form
      onSubmit={submit}
      onDragOver={(event) => { event.preventDefault(); setDragging(true) }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault()
        setDragging(false)
        setFile(event.dataTransfer.files?.[0] || null)
      }}
      className={`rounded-2xl border bg-slate-900/70 p-4 ${dragging ? 'border-cyan-400' : 'border-slate-800'}`}
    >
      <h2 className="text-sm font-semibold text-slate-100">Upload dataset</h2>
      <p className="mt-1 text-[10px] text-slate-500">Drop a file or choose below. Files are stored locally, limited to 50 MB. CSV is required for model training.</p>
      <div className="mt-3 grid gap-2 sm:grid-cols-[1fr_auto]">
        <input type="file" accept=".csv,.json,.jpg,.jpeg,.png,.wav" onChange={(event) => setFile(event.target.files?.[0] || null)} className="min-w-0 text-xs text-slate-400 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-800 file:px-3 file:py-2 file:text-xs file:text-slate-200" />
        <select value={dataType} onChange={(event) => setDataType(event.target.value)} className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200"><option value="tabular">Tabular</option><option value="wildlife">Wildlife</option><option value="fire">Fire</option><option value="image">Image</option><option value="audio">Audio</option></select>
      </div>
      <button disabled={!file || busy} className="mt-3 rounded-lg bg-cyan-500/10 px-3 py-2 text-xs text-cyan-200 disabled:opacity-40">{busy ? 'Uploading…' : 'Import dataset'}</button>
    </form>
  )
}
