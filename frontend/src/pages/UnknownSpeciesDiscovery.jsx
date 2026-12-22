import { useCallback, useEffect, useState } from 'react'
import { Sparkles } from 'lucide-react'
import { AcousticNoveltyBrowser } from '../components/AcousticNoveltyBrowser'
import { BehaviorAnomalyMap } from '../components/BehaviorAnomalyMap'
import { ResearchExporter } from '../components/ResearchExporter'
import { UnknownSpeciesGallery } from '../components/UnknownSpeciesGallery'
import discoveryService from '../services/discoveryService'
import { getUserFriendlyError } from '../services/api'

/**
 * Novelty-cluster and anomaly review workspace.
 */
export default function UnknownSpeciesDiscovery() {
  const [unknownSpecies, setUnknownSpecies] = useState([])
  const [anomalies, setAnomalies] = useState([])
  const [calls, setCalls] = useState([])
  const [summary, setSummary] = useState({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const refresh = useCallback(async (signal) => {
    try {
      const [unknown, anomalyResult, callResult, researchSummary] = await Promise.all([
        discoveryService.getUnknownSpecies({ signal }),
        discoveryService.getAnomalies({ signal }),
        discoveryService.getNovelCalls({ signal }),
        discoveryService.getResearchSummary({ signal }),
      ])
      setUnknownSpecies(unknown.unknown_species || [])
      setAnomalies(anomalyResult.anomalies || [])
      setCalls(callResult.novel_calls || [])
      setSummary(researchSummary)
    } catch (requestError) {
      if (!signal?.aborted) setError(getUserFriendlyError(requestError))
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    return () => controller.abort()
  }, [refresh])

  const runAnalysis = useCallback(async (action) => {
    setBusy(true)
    setError('')
    try {
      await action()
      await refresh()
    } catch (requestError) {
      setError(getUserFriendlyError(requestError))
    } finally {
      setBusy(false)
    }
  }, [refresh])

  const saveLabel = useCallback((id, payload) =>
    runAnalysis(() => discoveryService.submitHumanLabel(id, payload)), [runAnalysis])

  return (
    <div className="mx-auto max-w-[1500px] space-y-5 pb-10">
      <header>
        <p className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-violet-400"><Sparkles className="h-4 w-4" /> Research workspace</p>
        <h1 className="mt-2 text-3xl font-semibold text-white">Unknown Species & Biological Anomalies</h1>
        <p className="mt-2 max-w-4xl text-sm text-slate-400">Novelty scores identify observations that differ from a supplied reference set; they do not prove a new species or unusual behavior.</p>
      </header>
      {error && <p role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/5 p-3 text-xs text-rose-200">{error}</p>}
      <div className="flex flex-wrap gap-2">
        <button type="button" disabled={busy} onClick={() => void runAnalysis(() => discoveryService.analyzeBehavior())} className="rounded-lg border border-amber-500/30 px-3 py-2 text-xs text-amber-200 disabled:opacity-50">{busy ? 'Analyzing…' : 'Analyze behavior records'}</button>
        <button type="button" disabled={busy} onClick={() => void runAnalysis(() => discoveryService.analyzeNovelAcoustics())} className="rounded-lg border border-violet-500/30 px-3 py-2 text-xs text-violet-200 disabled:opacity-50">Cluster novel acoustic features</button>
      </div>
      <div className="grid items-start gap-5 xl:grid-cols-[21rem_minmax(0,1fr)_21rem]">
        <UnknownSpeciesGallery items={unknownSpecies} onLabel={saveLabel} busy={busy} />
        <div className="space-y-5">
          <BehaviorAnomalyMap anomalies={anomalies} />
          <AcousticNoveltyBrowser calls={calls} />
        </div>
        <aside className="space-y-5">
          <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
            <h2 className="text-sm font-semibold text-slate-100">Classification context</h2>
            <p className="mt-2 text-xs leading-relaxed text-slate-500">A pretrained CNN embedding and at least eight known reference vectors are required to run novelty models. Neither reference data nor model weights are bundled.</p>
            <ul className="mt-3 space-y-2 text-[10px] text-slate-400">
              <li>Unknown ID is temporary and cluster-based.</li>
              <li>Human taxon suggestions remain unverified.</li>
              <li>Confidence is not a posterior species probability.</li>
            </ul>
          </section>
          <ResearchExporter unknownSpecies={unknownSpecies} calls={calls} summary={summary} />
        </aside>
      </div>
    </div>
  )
}
