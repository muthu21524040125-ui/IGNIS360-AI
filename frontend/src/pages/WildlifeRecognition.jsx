import { useCallback, useMemo, useState } from 'react'
import { Activity, Leaf, Radio, ShieldAlert } from 'lucide-react'
import { MovementTracker } from '../components/MovementTracker'
import { SpeciesDetector } from '../components/SpeciesDetector'
import { WildlifeMap } from '../components/WildlifeMap'
import { useWildtraceData } from '../hooks/useWildtraceData'
import { getUserFriendlyError } from '../services/api'
import wildtraceService from '../services/wildtraceService'

/**
 * Evidence-bounded camera-trap recognition and observation workspace.
 */
export default function WildlifeRecognition() {
  const data = useWildtraceData()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [riskResults, setRiskResults] = useState([])
  const [firePoint, setFirePoint] = useState({ fire_x: 50, fire_y: 50, fire_radius: 20 })

  const speciesCounts = useMemo(() => {
    const counts = new Map()
    for (const observation of data.observations) {
      counts.set(observation.species, (counts.get(observation.species) || 0) + 1)
    }
    return [...counts.entries()].sort((first, second) => second[1] - first[1])
  }, [data.observations])

  const withBusy = useCallback(async (callback) => {
    setBusy(true)
    setError('')
    try {
      return await callback()
    } catch (requestError) {
      setError(getUserFriendlyError(requestError))
      throw requestError
    } finally {
      setBusy(false)
    }
  }, [])

  const detect = useCallback((file, location) =>
    withBusy(async () => {
      const result = await wildtraceService.detectSpecies(file, location)
      await data.refresh()
      return result
    }), [data.refresh, withBusy])

  const addDemoData = useCallback(() =>
    withBusy(async () => {
      const result = await wildtraceService.createSyntheticDemo({
        count: 30,
        acoustic_count: 8,
        ...firePoint,
      })
      await data.refresh()
      return result
    }), [data.refresh, firePoint, withBusy])

  const loadRisk = useCallback(() =>
    withBusy(async () => {
      const result = await wildtraceService.getSpeciesAtRisk(firePoint)
      setRiskResults(result.species_at_risk || [])
      return result
    }), [firePoint, withBusy])

  return (
    <div className="mx-auto max-w-[1600px] space-y-5 pb-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-emerald-400"><Leaf className="h-4 w-4" /> WILDTRACE · Wildlife intelligence</p>
          <h1 className="mt-2 text-3xl font-semibold text-white">Wildlife Recognition</h1>
          <p className="mt-2 max-w-3xl text-sm text-slate-400">Camera-trap observations, movement context, and wildfire-proximity triage. No species inference is presented without a configured model.</p>
        </div>
        <span className="flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-xs text-slate-400">
          <Radio className={`h-3.5 w-3.5 ${data.socketStatus === 'connected' ? 'text-emerald-400' : 'text-slate-600'}`} />
          Observation stream {data.socketStatus}
        </span>
      </header>

      {(error || data.error) && <p role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/5 p-3 text-xs text-rose-200">{error || data.error}</p>}

      <div className="grid items-start gap-5 xl:grid-cols-[20rem_minmax(0,1fr)_18rem]">
        <SpeciesDetector onDetect={detect} busy={busy} />
        <WildlifeMap observations={data.observations} tracks={data.tracks} />
        <aside className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center gap-2"><Activity className="h-4 w-4 text-emerald-400" /><h2 className="text-sm font-semibold text-slate-100">Species statistics</h2></div>
          <p className="text-xs text-slate-500">{data.observations.length} total records · synthetic records are explicitly labelled.</p>
          <ul className="space-y-2">
            {speciesCounts.slice(0, 8).map(([species, count]) => (
              <li key={species} className="flex justify-between rounded-lg bg-slate-950 px-3 py-2 text-xs">
                <span className="text-slate-300">{species}</span><span className="font-mono text-slate-400">{count}</span>
              </li>
            ))}
            {!speciesCounts.length && <li className="text-xs text-slate-500">No observations available.</li>}
          </ul>
          <div className="border-t border-slate-800 pt-3">
            <h3 className="flex items-center gap-2 text-xs font-medium text-slate-200"><ShieldAlert className="h-3.5 w-3.5 text-amber-400" />Potentially exposed</h3>
            <div className="mt-2 grid grid-cols-3 gap-1">
              {Object.entries(firePoint).map(([key, value]) => (
                <label key={key} className="text-[9px] text-slate-500">
                  {key.replace('fire_', '')}
                  <input className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-1 py-1 text-[10px] text-slate-200" type="number" value={value} onChange={(event) => setFirePoint((current) => ({ ...current, [key]: Number(event.target.value) }))} />
                </label>
              ))}
            </div>
            <button type="button" onClick={() => void loadRisk()} disabled={busy} className="mt-2 w-full rounded-lg border border-amber-500/30 px-2 py-2 text-[10px] text-amber-200 disabled:opacity-50">Rank supplied observations</button>
            <ul className="mt-2 space-y-1">
              {riskResults.map((item) => <li className="text-[10px] text-slate-400" key={item.species}>{item.species} · proximity {Math.round(item.proximity_score * 100)}%{item.synthetic ? ' · synthetic' : ''}</li>)}
            </ul>
          </div>
          <button type="button" onClick={() => void addDemoData()} disabled={busy} className="w-full rounded-lg bg-slate-800 px-3 py-2 text-[10px] font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-50">Load labelled synthetic demo data</button>
          <p className="text-[9px] leading-relaxed text-amber-300">Synthetic demo data is not evidence of real species presence, behavior, or displacement.</p>
        </aside>
      </div>

      <div className="grid gap-5 lg:grid-cols-[1fr_1fr]">
        <MovementTracker tracks={data.tracks} />
        <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <h2 className="text-sm font-semibold text-slate-100">Recent detections</h2>
          <div className="mt-3 max-h-80 divide-y divide-slate-800 overflow-auto">
            {data.observations.slice(0, 30).map((item) => (
              <article className="flex flex-wrap items-center justify-between gap-2 py-2 text-xs" key={item.id}>
                <span className="text-slate-200">{item.species}<span className="ml-2 text-[9px] text-slate-500">{item.is_synthetic ? 'SYNTHETIC' : item.source}</span></span>
                <span className="text-slate-400">{Math.round(item.confidence * 100)}% · {new Date(item.timestamp).toLocaleString()}</span>
              </article>
            ))}
            {!data.observations.length && <p className="py-4 text-xs text-slate-500">{data.loading ? 'Loading observations…' : 'No observations have been saved.'}</p>}
          </div>
        </section>
      </div>
    </div>
  )
}
