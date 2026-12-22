import { useMemo, useState } from 'react'
import { Download, Layers3, MapPinned, Plus, Minus } from 'lucide-react'

const COLS = 24
const ROWS = 16

function exportTwin(data) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'forest-digital-twin-demo.json'
  link.click()
  URL.revokeObjectURL(url)
}

export default function ForestDigitalTwin() {
  const [zoom, setZoom] = useState(1)
  const [canopy, setCanopy] = useState(72)
  const [showTerrain, setShowTerrain] = useState(true)
  const [showWildlife, setShowWildlife] = useState(true)
  const [selected, setSelected] = useState({ row: 7, col: 12 })

  const cells = useMemo(() => {
    return Array.from({ length: ROWS }, (_, row) =>
      Array.from({ length: COLS }, (_, col) => {
        const terrain = 24 + ((row * 11 + col * 7 + (row * col) % 13) % 58)
        const canopyLevel = canopy * 0.55 + ((row * 17 + col * 9) % 45)
        const wildlife = ((row + 3) * (col + 5)) % 29 === 0
        return { row, col, terrain, canopyLevel, wildlife }
      }),
    ).flat()
  }, [canopy])

  const selectedCell = cells.find((cell) => cell.row === selected.row && cell.col === selected.col)
  const payload = {
    mode: 'synthetic-demo',
    source: 'client-generated',
    canopy_percent: canopy,
    selected_cell: selected,
    grid: { rows: ROWS, cols: COLS },
  }

  return (
    <div className="mx-auto max-w-[1500px] space-y-5 pb-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-emerald-400">Intelligence · Synthetic workspace</p>
          <h1 className="mt-2 text-3xl font-semibold text-white">Forest Digital Twin</h1>
          <p className="mt-2 max-w-3xl text-sm text-slate-400">Interactive synthetic terrain for terrain, canopy, and wildlife-context review. It is not a geographic or field-observation product.</p>
        </div>
        <button type="button" onClick={() => exportTwin(payload)} className="flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:border-slate-500"><Download className="h-3.5 w-3.5" />Export demo data</button>
      </header>

      <div className="grid items-start gap-5 xl:grid-cols-[16rem_minmax(0,1fr)_18rem]">
        <aside className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center gap-2"><Layers3 className="h-4 w-4 text-emerald-400" /><h2 className="text-sm font-semibold text-slate-100">Map layers</h2></div>
          <label className="flex items-center justify-between text-xs text-slate-300"><span>Terrain relief</span><input type="checkbox" checked={showTerrain} onChange={(event) => setShowTerrain(event.target.checked)} /></label>
          <label className="flex items-center justify-between text-xs text-slate-300"><span>Wildlife markers</span><input type="checkbox" checked={showWildlife} onChange={(event) => setShowWildlife(event.target.checked)} /></label>
          <label className="block text-xs text-slate-400"><span className="mb-2 flex justify-between"><span>Canopy cover</span><span className="font-mono text-slate-200">{canopy}%</span></span><input className="w-full accent-emerald-400" type="range" min="10" max="100" value={canopy} onChange={(event) => setCanopy(Number(event.target.value))} /></label>
          <div className="border-t border-slate-800 pt-4">
            <p className="mb-2 text-[10px] uppercase tracking-wider text-slate-500">Zoom</p>
            <div className="flex gap-2">
              <button type="button" onClick={() => setZoom((value) => Math.max(0.7, value - 0.1))} className="grid h-9 flex-1 place-items-center rounded-lg border border-slate-700 text-slate-300"><Minus className="h-4 w-4" /></button>
              <button type="button" onClick={() => setZoom((value) => Math.min(1.5, value + 0.1))} className="grid h-9 flex-1 place-items-center rounded-lg border border-slate-700 text-slate-300"><Plus className="h-4 w-4" /></button>
            </div>
          </div>
        </aside>

        <section className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-950 p-3">
          <div className="mb-3 flex items-center justify-between text-xs"><span className="flex items-center gap-2 text-slate-300"><MapPinned className="h-4 w-4 text-emerald-400" />Synthetic grid {ROWS} × {COLS}</span><span className="text-slate-500">{Math.round(zoom * 100)}%</span></div>
          <div className="h-[520px] overflow-auto rounded-xl border border-slate-800 bg-[radial-gradient(circle_at_20%_20%,#164e38,#0f172a_45%,#020617)] p-6">
            <div className="mx-auto grid h-full min-w-[760px] gap-px" style={{ gridTemplateColumns: `repeat(${COLS}, minmax(0, 1fr))`, transform: `scale(${zoom})`, transformOrigin: 'center' }}>
              {cells.map((cell) => {
                const green = showTerrain ? Math.round(35 + cell.terrain * 0.45) : 48
                const selectedClass = selected.row === cell.row && selected.col === cell.col ? 'ring-2 ring-emerald-300 z-10' : ''
                return (
                  <button
                    type="button"
                    key={`${cell.row}-${cell.col}`}
                    aria-label={`Terrain cell ${cell.row + 1}, ${cell.col + 1}`}
                    onClick={() => setSelected({ row: cell.row, col: cell.col })}
                    className={`relative min-h-7 rounded-sm transition hover:brightness-125 ${selectedClass}`}
                    style={{ backgroundColor: `rgb(${Math.round(green * 0.45)}, ${green}, ${Math.round(green * 0.55)})`, opacity: 0.55 + Math.min(0.45, cell.canopyLevel / 160) }}
                  >
                    {showWildlife && cell.wildlife && <span className="absolute inset-0 m-auto h-1.5 w-1.5 rounded-full bg-amber-300 shadow-[0_0_8px_rgba(252,211,77,.8)]" />}
                  </button>
                )
              })}
            </div>
          </div>
        </section>

        <aside className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <h2 className="text-sm font-semibold text-slate-100">Selected cell</h2>
          {selectedCell && <dl className="mt-4 space-y-3 text-xs">
            <div className="flex justify-between"><dt className="text-slate-500">Cell</dt><dd className="font-mono text-slate-200">{selected.row + 1}, {selected.col + 1}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Synthetic elevation</dt><dd className="font-mono text-slate-200">{selectedCell.terrain * 12} m</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Canopy proxy</dt><dd className="font-mono text-slate-200">{Math.min(100, Math.round(selectedCell.canopyLevel))}%</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Wildlife marker</dt><dd className={selectedCell.wildlife ? 'text-amber-300' : 'text-slate-500'}>{selectedCell.wildlife ? 'Candidate' : 'None'}</dd></div>
          </dl>}
          <p className="mt-5 border-t border-slate-800 pt-4 text-[10px] leading-relaxed text-slate-500">All terrain and marker values are deterministic client-side demo values, not measured forest data.</p>
        </aside>
      </div>
    </div>
  )
}
