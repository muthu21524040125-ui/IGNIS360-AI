import { useCallback, useEffect, useState } from 'react'
import { getUserFriendlyError } from '../services/api'
import agentService from '../services/agentService'
import ignisService from '../services/ignisService'
import { AgentFleetDashboard } from '../components/AgentFleetDashboard'
import { CommunicationLog } from '../components/CommunicationLog'
import { MissionPanel } from '../components/MissionPanel'
import { ResourcePlanningPanel } from '../components/ResourcePlanningPanel'
import mlService from '../services/mlService'

/**
 * Device-free agent planning workspace.
 */
export default function AgentOperations({ title, focus = 'all' }) {
  const [state, setState] = useState({})
  const [busy, setBusy] = useState(false)
  const [hazardMode, setHazardMode] = useState(false)
  const [error, setError] = useState('')
  const [resourcePlan, setResourcePlan] = useState(null)
  const refresh = useCallback(async (signal) => {
    try { setState(await agentService.getAgentStatus({ signal })) } catch (requestError) {
      if (!signal?.aborted) setError(getUserFriendlyError(requestError))
    }
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    return () => controller.abort()
  }, [refresh])
  const perform = useCallback(async (action) => {
    setBusy(true)
    setError('')
    try { await action(); await refresh() } catch (requestError) {
      setError(getUserFriendlyError(requestError))
    } finally { setBusy(false) }
  }, [refresh])
  const toggleHazard = useCallback((row, col) => {
    if (!hazardMode) return
    const blocked = (state.grid?.blocked_cells || []).map(([r, c]) => [r, c])
    const existing = blocked.findIndex(([r, c]) => r === row && c === col)
    if (existing >= 0) blocked.splice(existing, 1)
    else blocked.push([row, col])
    void perform(() => agentService.updateAgentHazards(blocked))
  }, [hazardMode, perform, state.grid?.blocked_cells])
  const syncFireGrid = useCallback(async () => {
    await perform(async () => {
      const simulation = await ignisService.getSimulationStatus()
      const source = simulation.fireStateGrid || []
      const blocked = []
      for (let row = 0; row < 20; row += 1) {
        for (let col = 0; col < 20; col += 1) {
          const sourceRow = Math.min(source.length - 1, row * 2)
          const sourceCol = Math.min((source[sourceRow]?.length || 1) - 1, col * 2)
          const state = source[sourceRow]?.[sourceCol]
          if (state === 1 || state === 2) blocked.push([row, col])
        }
      }
      await agentService.updateAgentHazards(blocked, simulation.simulationId)
    })
  }, [perform])
  const visibleAgents = (state.agents || []).filter((agent) => focus === 'all' || agent.kind === focus)
  const visibleTasks = (state.tasks || []).filter((task) => focus === 'all' || task.kind === focus)
  const visibleState = { ...state, agents: visibleAgents, tasks: visibleTasks }

  return (
    <div className="mx-auto max-w-[1500px] space-y-5 pb-10">
      <header>
        <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-cyan-400">Agent coordination · research prototype</p>
        <h1 className="mt-2 text-3xl font-semibold text-white">{title}</h1>
        <p className="mt-2 max-w-4xl text-sm text-slate-400">Plan simulated firefighter, drone, and rescue missions on a grid. No physical devices or emergency dispatch systems are connected.</p>
      </header>
      {error && <p role="alert" className="rounded-xl border border-rose-500/30 p-3 text-xs text-rose-200">{error}</p>}
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" onClick={() => setHazardMode((active) => !active)} className={`rounded-lg border px-3 py-2 text-xs ${hazardMode ? 'border-amber-400/50 text-amber-200' : 'border-slate-700 text-slate-400'}`}>Toggle hazard edit</button>
        <button type="button" disabled={busy} onClick={() => void syncFireGrid()} className="rounded-lg border border-orange-500/30 px-3 py-2 text-xs text-orange-200 disabled:opacity-50">Sync latest fire grid as hazards</button>
        <span className="text-[10px] text-slate-500">Four-direction A* · explicit one-step simulation · heuristic allocation</span>
      </div>
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <AgentFleetDashboard state={visibleState} selectedHazard={hazardMode} onToggleHazard={toggleHazard} />
        <div className="space-y-5">
          <MissionPanel
            tasks={visibleTasks}
            busy={busy}
            onDispatch={(payload) => perform(() => agentService.dispatchAgentTask(payload))}
            onAdvance={() => perform(() => agentService.advanceAgents())}
            onComplete={(id) => perform(() => agentService.completeAgentTask(id))}
            onSuppress={(id) => perform(() => agentService.suppressFromAgentTask(id))}
          />
          <CommunicationLog events={state.events || []} />
          <ResourcePlanningPanel
            result={resourcePlan}
            busy={busy}
            onPlan={(payload) => perform(async () => setResourcePlan(await mlService.planResources(payload)))}
          />
        </div>
      </div>
    </div>
  )
}
