import { useEffect, useState } from 'react'

/**
 * Camera-trap upload view with confidence and detector-provided boxes.
 */
export function SpeciesDetector({ onDetect, busy = false }) {
  const [file, setFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [imageSize, setImageSize] = useState({ width: 0, height: 0 })
  const [location, setLocation] = useState({ x: 50, y: 50 })
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!file) {
      setPreviewUrl('')
      return undefined
    }
    const url = URL.createObjectURL(file)
    setPreviewUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  const submit = async (event) => {
    event.preventDefault()
    if (!file) return
    setError('')
    setResult(null)
    try {
      setResult(await onDetect(file, location))
    } catch (requestError) {
      setError(requestError.message || 'Image analysis failed.')
    }
  }

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Species detector</h2>
      <p className="mt-1 text-xs leading-relaxed text-slate-500">
        Requires a compatible local pretrained detector and label file. A still frame cannot establish distress behavior.
      </p>
      <form className="mt-4 space-y-3" onSubmit={submit}>
        <label className="block cursor-pointer rounded-xl border border-dashed border-slate-700 bg-slate-950/60 p-4 text-center text-xs text-slate-400 hover:border-emerald-500/60">
          <span>{file ? file.name : 'Choose a camera-trap image'}</span>
          <input
            type="file"
            accept="image/*"
            className="sr-only"
            onChange={(event) => setFile(event.target.files?.[0] || null)}
          />
        </label>
        <div className="grid grid-cols-2 gap-3">
          <label className="text-[11px] text-slate-500">Map X
            <input className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-2 py-2 text-sm text-slate-100" type="number" value={location.x} onChange={(event) => setLocation((current) => ({ ...current, x: Number(event.target.value) }))} />
          </label>
          <label className="text-[11px] text-slate-500">Map Y
            <input className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-2 py-2 text-sm text-slate-100" type="number" value={location.y} onChange={(event) => setLocation((current) => ({ ...current, y: Number(event.target.value) }))} />
          </label>
        </div>
        <button className="w-full rounded-lg bg-emerald-500 px-3 py-2 text-xs font-semibold text-slate-950 disabled:opacity-50" type="submit" disabled={!file || busy}>
          {busy ? 'Analyzing…' : 'Analyze and save observations'}
        </button>
      </form>
      {previewUrl && (
        <div className="relative mt-4 inline-block max-w-full">
          <img src={previewUrl} alt="Uploaded camera-trap frame" onLoad={(event) => setImageSize({ width: event.currentTarget.naturalWidth, height: event.currentTarget.naturalHeight })} className="max-h-64 max-w-full rounded-lg object-contain" />
          {(result?.detections || []).map((detection, index) => {
            const box = detection.bounding_box
            return (
              <div
                key={`${detection.species}-${index}`}
                className="absolute border-2 border-emerald-400"
                style={{
                  left: `${box.x / imageSize.width * 100}%`,
                  top: `${box.y / imageSize.height * 100}%`,
                  width: `${box.width / imageSize.width * 100}%`,
                  height: `${box.height / imageSize.height * 100}%`,
                }}
              />
            )
          })}
        </div>
      )}
      {error && <p role="alert" className="mt-3 text-xs text-rose-300">{error}</p>}
      {result?.detections?.length === 0 && (
        <p className="mt-3 rounded-lg bg-slate-950 p-3 text-xs text-slate-400">No detections above the configured confidence threshold.</p>
      )}
      {result?.detections?.map((detection, index) => (
        <div className="mt-2 rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs" key={`${detection.species}-${index}`}>
          <div className="flex justify-between gap-2 text-slate-100">
            <strong>{detection.species}</strong>
            <span>{Math.round(detection.confidence * 100)}% confidence</span>
          </div>
          <p className="mt-1 text-slate-500">{detection.species_group} · behavior unclassified</p>
        </div>
      ))}
      {result && (
        <p className="mt-3 text-[10px] text-amber-300">
          Classification confidence depends on the configured model and is not a validated ecological assessment.
        </p>
      )}
    </section>
  )
}
