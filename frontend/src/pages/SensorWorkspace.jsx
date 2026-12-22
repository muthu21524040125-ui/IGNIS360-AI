import { useEffect, useMemo, useState } from 'react'
import { Activity, Camera, Play, Square, Upload } from 'lucide-react'

export default function SensorWorkspace({ mode }) {
  const isThermal = mode === 'thermal'
  const title = isThermal ? 'Thermal Intelligence' : 'RGB Camera Intelligence'
  const accent = isThermal ? 'text-orange-400' : 'text-sky-400'
  const [running, setRunning] = useState(false)
  const [frame, setFrame] = useState(0)
  const [fileUrl, setFileUrl] = useState('')
  const [fileName, setFileName] = useState('')

  useEffect(() => {
    if (!running) return undefined
    const timer = window.setInterval(() => setFrame((value) => (value + 1) % 100), 180)
    return () => window.clearInterval(timer)
  }, [running])

  useEffect(() => () => {
    if (fileUrl) URL.revokeObjectURL(fileUrl)
  }, [fileUrl])

  const detections = useMemo(() => {
    const phase = frame / 100
    return [
      { id: 1, x: 22 + 18 * Math.sin(phase * Math.PI * 2), y: 34 + 8 * Math.cos(phase * Math.PI), confidence: 0.76, label: isThermal ? 'Heat candidate' : 'Vegetation' },
      { id: 2, x: 68 + 12 * Math.cos(phase * Math.PI * 1.5), y: 58 + 10 * Math.sin(phase * Math.PI), confidence: 0.64, label: isThermal ? 'Warm region' : 'Structure' },
    ]
  }, [frame, isThermal])

  const handleFile = (event) => {
    const file = event.target.files?.[0]
    if (!file) return
    if (fileUrl) URL.revokeObjectURL(fileUrl)
    setFileName(file.name)
    setFileUrl(URL.createObjectURL(file))
    setRunning(false)
  }

  return (
    <div className="mx-auto max-w-[1500px] space-y-5 pb-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className={`text-[10px] font-semibold uppercase tracking-[0.22em] ${accent}`}>Visual intelligence · Demo workspace</p>
          <h1 className="mt-2 text-3xl font-semibold text-white">{title}</h1>
          <p className="mt-2 max-w-3xl text-sm text-slate-400">Runs a clearly labelled local frame simulation or previews an uploaded image. No live camera, thermal sensor, or inference model is connected.</p>
        </div>
        <div className="flex gap-2">
          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:border-slate-500">
            <Upload className="h-3.5 w-3.5" />Upload image
            <input className="hidden" type="file" accept="image/*" onChange={handleFile} />
          </label>
          <button type="button" onClick={() => setRunning((value) => !value)} className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold ${running ? 'bg-rose-500 text-white' : isThermal ? 'bg-orange-400 text-slate-950' : 'bg-sky-400 text-slate-950'}`}>
            {running ? <Square className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            {running ? 'Stop demo' : 'Run demo'}
          </button>
        </div>
      </header>

      <div className="grid items-start gap-5 xl:grid-cols-[16rem_minmax(0,1fr)_18rem]">
        <aside className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center gap-2"><Camera className={`h-4 w-4 ${accent}`} /><h2 className="text-sm font-semibold text-slate-100">Source</h2></div>
          <div className="rounded-lg bg-slate-950 p-3 text-xs"><p className="text-slate-400">{fileName || 'Synthetic frame stream'}</p><p className="mt-1 text-[10px] text-slate-500">{fileName ? 'Local preview only' : 'Generated in the browser'}</p></div>
          <label className="block text-xs text-slate-400"><span className="mb-2 block">Simulation frame</span><input className="w-full accent-sky-400" type="range" min="0" max="99" value={frame} onChange={(event) => setFrame(Number(event.target.value))} /></label>
        </aside>

        <section className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-950 p-3">
          <div className="relative h-[520px] overflow-hidden rounded-xl border border-slate-800" style={{ background: isThermal ? 'radial-gradient(circle at 35% 45%, #fed7aa 0 3%, #f97316 8%, #7f1d1d 19%, #0f172a 48%, #020617 100%)' : 'linear-gradient(135deg,#334155 0%,#1e293b 45%,#14532d 46%,#052e16 100%)' }}>
            {fileUrl && <img src={fileUrl} alt={`Local preview of ${fileName}`} className="h-full w-full object-contain" />}
            {!fileUrl && (
              <div className="absolute inset-0 opacity-70" style={{ backgroundImage: 'linear-gradient(rgba(148,163,184,.08) 1px, transparent 1px), linear-gradient(90deg,rgba(148,163,184,.08) 1px, transparent 1px)', backgroundSize: '32px 32px' }} />
            )}
            {detections.map((item) => (
              <div key={item.id} className={`absolute grid h-20 w-20 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full border ${isThermal ? 'border-orange-300/70 bg-orange-400/10' : 'border-sky-300/70 bg-sky-400/10'}`} style={{ left: `${item.x}%`, top: `${item.y}%` }}>
                <span className="absolute -bottom-5 whitespace-nowrap rounded bg-slate-950 px-2 py-1 text-[9px] text-slate-200">{item.label} · {Math.round(item.confidence * 100)}%</span>
              </div>
            ))}
            <span className="absolute left-3 top-3 rounded-full border border-slate-700 bg-slate-950/80 px-2 py-1 text-[9px] uppercase tracking-wider text-slate-400">{running ? 'Simulated stream' : fileName ? 'Uploaded preview' : 'Paused demo'} · frame {frame}</span>
          </div>
        </section>

        <aside className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center gap-2"><Activity className={`h-4 w-4 ${accent}`} /><h2 className="text-sm font-semibold text-slate-100">Detection review</h2></div>
          <div className="divide-y divide-slate-800">
            {detections.map((item) => <div key={item.id} className="flex items-center justify-between py-3 text-xs"><span className="text-slate-300">{item.label}</span><span className="font-mono text-slate-500">{Math.round(item.confidence * 100)}%</span></div>)}
          </div>
          <p className="border-t border-slate-800 pt-4 text-[10px] leading-relaxed text-amber-200">Candidates are synthetic UI markers and do not represent validated detections.</p>
        </aside>
      </div>
    </div>
  )
}
