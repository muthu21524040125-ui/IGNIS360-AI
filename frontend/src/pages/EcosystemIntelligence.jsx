import { useCallback, useEffect, useMemo, useState } from 'react'
import { Compass, ShieldAlert } from 'lucide-react'
import { EvacuationCorridors } from '../components/EvacuationCorridors'
import { WildlifeMap } from '../components/WildlifeMap'
import { BehaviorAnomalyMap } from '../components/BehaviorAnomalyMap'
import { EcosystemHealthDashboard } from '../components/EcosystemHealthDashboard'
import { useWildtraceData } from '../hooks/useWildtraceData'
import discoveryService from '../services/discoveryService'
import { getUserFriendlyError } from '../services/api'
import wildtraceService from '../services/wildtraceService'

/**
 * Ecosystem exposure and rescue-priority review; does not dispatch real teams.
 */
export default function EcosystemIntelligence() {
  const data = useWildtraceData()
  const [fireGrid, setFireGrid] = useState([])
  const [atRisk, setAtRisk] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [reviewedSpecies, setReviewedSpecies] = useState([])
  const [ecosystemStatus, setEcosystemStatus] = useState({})
  const [anomalies, setAnomalies] = useState([])
  const fireCenter = useMemo(() => {
    const points = []
    for (let row = 0; row < fireGrid.length; row += 1) {
      for (let col = 0; col < (fireGrid[row] || []).length; col += 1) {
        if ([1, 2].includes(fireGrid[row][col])) {
          points.push({
            x: ((col + 0.5) / fireGrid[row].length) * 100,
            y: ((row + 0.5) / fireGrid.length) * 100,
          })
        }
      }
    }
    if (!points.length) return undefined
    return {
      x: points.reduce((sum, point) => sum + point.x, 0) / points.length,
      y: points.reduce((sum, point) => sum + point.y, 0) / points.length,
      radius: Math.max(4, Math.min(25, Math.sqrt(points.length) * 1.5)),
    }
  }, [fireGrid])

  useEffect(() => {
    const controller = new AbortController()
    // Use a bounded demo grid until a specific simulation is selected.
    const demoGrid = Array.from({ length: 24 }, (_, row) =>
      Array.from({ length: 24 }, (_, col) =>
        (row - 13) ** 2 + (col - 11) ** 2 < 48
          ? ((row + col) % 3 === 0 ? 2 : 1)
          : 0,
      ),
    )
    setFireGrid(demoGrid)
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([
      discoveryService.getEcosystemStatus({ signal: controller.signal }),
      discoveryService.getAnomalies({ signal: controller.signal }),
    ]).then(([status, anomalyResult]) => {
      setEcosystemStatus(status)
      setAnomalies(anomalyResult.anomalies || [])
    }).catch((requestError) => {
      if (!controller.signal.aborted) setError(getUserFriendlyError(requestError))
    })
    return () => controller.abort()
  }, [])

  const perform = useCallback(async (callback) => {
    setBusy(true)
    setError('')
    try {
      return await callback()
    } catch (requestError) {
      setError(getUserFriendlyError(requestError))
      return undefined
    } finally {
      setBusy(false)
    }
  }, [])

  const predictCorridors = useCallback(() => perform(async () => {
    const parameters = {
      fire_x: fireCenter?.x ?? 50,
      fire_y: fireCenter?.y ?? 50,
      fire_radius: fireCenter?.radius ?? 20,
      map_extent: 100,
    }
    await wildtraceService.predictEvacuationCorridors(parameters)
    await data.refresh()
  }), [data.refresh, fireCenter, perform])

  const loadAtRisk = useCallback(() => perform(async () => {
    const results = await wildtraceService.getSpeciesAtRisk({
      fire_x: fireCenter?.x ?? 50,
      fire_y: fireCenter?.y ?? 50,
      fire_radius: fireCenter?.radius ?? 20,
    })
    setAtRisk(results.species_at_risk || [])
    return results
  }), [fireCenter, perform])

  const nearbyObservations = useMemo(() => {
    if (!fireCenter) return []
    return data.observations.filter((observation) =>
      Number.isFinite(observation.x)
      && Number.isFinite(observation.y)
      && Math.hypot(observation.x - fireCenter.x, observation.y - fireCenter.y) <= fireCenter.radius,
    )
  }, [data.observations, fireCenter])

  return (
    <div className="mx-auto max-w-[1600px] space-y-5 pb-10">
      <header>
        <p className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-emerald-400"><Compass className="h-4 w-4" /> Ecosystem intelligence</p>
        <h1 className="mt-2 text-3xl font-semibold text-white">Wildlife & Ecosystem Operations</h1>
        <p className="mt-2 max-w-4xl text-sm text-slate-400">Combines wildlife observations with the latest IGNIS fire grid. Route and exposure views are candidate analyses only, not safety guidance or rescue dispatch.</p>
      </header>
      {error && <p role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/5 p-3 text-xs text-rose-200">{error}</p>}
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_24rem]">
        <WildlifeMap observations={data.observations} tracks={data.tracks} corridors={data.corridors} fireCenter={fireCenter} fireGrid={fireGrid} />
        <div className="space-y-5">
          <EvacuationCorridors corridors={data.corridors} onPredict={predictCorridors} busy={busy} />
          <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-100"><ShieldAlert className="h-4 w-4 text-amber-400" />Species exposure review</h2>
              <button type="button" disabled={busy} onClick={() => void loadAtRisk()} className="text-[10px] text-amber-300 disabled:opacity-50">Refresh</button>
            </div>
            <div className="grid items-start gap-5 xl:grid-cols-2">
              <EcosystemHealthDashboard status={ecosystemStatus} disruptions={ecosystemStatus.disruptions || []} />
              <BehaviorAnomalyMap anomalies={anomalies} />
            </div>
            <p className="mt-1 text-[10px] text-slate-500">Nearby observations in current grid overlay: {nearbyObservations.length}</p>
            <ul className="mt-3 space-y-2">
              {atRisk.map((item) => {
                const isReviewed = reviewedSpecies.includes(item.species)
                return <li key={item.species} className="flex items-center justify-between gap-2 rounded-lg bg-slate-950 p-2 text-xs">
                  <span className="text-slate-300">{item.species}<span className="ml-1 text-[9px] text-slate-500">{item.synthetic ? 'synthetic' : 'observed'}</span></span>
                  <button type="button" onClick={() => setReviewedSpecies((current) => isReviewed ? current.filter((species) => species !== item.species) : [...current, item.species])} className={`text-[9px] ${isReviewed ? 'text-emerald-300' : 'text-slate-500'}`}>{isReviewed ? 'Reviewed' : 'Mark reviewed'}</button>
                </li>
              })}
              {!atRisk.length && <li className="text-xs text-slate-500">Refresh exposure ranking to view records.</li>}
            </ul>
          </section>
        </div>
      </div>
      <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4 text-xs leading-relaxed text-amber-200">
        Rescue coordination is a review queue only. No emergency services, animal handlers, vehicles, or field dispatch systems are connected.
      </div>
    </div>
  )
}
