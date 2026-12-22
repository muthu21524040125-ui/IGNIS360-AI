import { Suspense, lazy, useCallback, useEffect, useMemo, useState } from 'react'
import { AlertTriangle, Radio } from 'lucide-react'
import { FireVisualization } from '../components/FireVisualization'
import { MetricsPanel } from '../components/MetricsPanel'
import { SimulationControls } from '../components/SimulationControls'
import { SuppressionTools } from '../components/SuppressionTools'
import { useAppContext } from '../context/AppContext'
import { useWebSocket } from '../hooks/useWebSocket'
import ignisService, { normalizeSimulationUpdate } from '../services/ignisService'
import { getUserFriendlyError } from '../services/api'

const ScenarioComparison = lazy(() =>
  import('../components/ScenarioComparison').then((module) => ({
    default: module.ScenarioComparison,
  })),
)

const INITIAL_CONFIG = Object.freeze({
  rows: 40,
  cols: 40,
  ignition_row: 20,
  ignition_col: 20,
  random_seed: 42,
  wind_speed_mps: 5,
  wind_direction_degrees: 0,
  temperature_celsius: 25,
  relative_humidity_percent: 35,
  fuel_moisture_percent: 15,
  vegetation_type: 'forest',
  vegetation_density: 0.7,
  resource_budget: 500,
})

/**
 * Interactive visualization for a qualitative, non-operational fire model.
 */
export default function WildFireSimulation() {
  const { backendStatus, backendError } = useAppContext()
  const [config, setConfig] = useState({ ...INITIAL_CONFIG })
  const [snapshot, setSnapshot] = useState(null)
  const [scenarios, setScenarios] = useState([])
  const [selectedCells, setSelectedCells] = useState([])
  const [selectionEnabled, setSelectionEnabled] = useState(false)
  const [suppressionEffectiveness, setSuppressionEffectiveness] = useState(0.8)
  const [speed, setSpeed] = useState(1)
  const [busyAction, setBusyAction] = useState('')
  const [scenarioLoading, setScenarioLoading] = useState(false)
  const [error, setError] = useState(null)

  const simulationId = snapshot?.simulationId
  const simulationStatus = snapshot?.status || 'idle'
  const metrics = snapshot?.metrics || {}

  const handleSocketMessage = useCallback((message) => {
    if (message && typeof message === 'object' && message.fire_state_grid) {
      setSnapshot(normalizeSimulationUpdate(message))
    }
  }, [])

  const socketUrl = useMemo(
    () => simulationId ? ignisService.getSimulationWebSocketUrl(simulationId) : '/ws',
    [simulationId],
  )
  const socket = useWebSocket({
    url: socketUrl,
    enabled: Boolean(simulationId),
    onMessage: handleSocketMessage,
  })

  const runAction = useCallback(async (action, callback) => {
    setBusyAction(action)
    setError(null)
    try {
      return await callback()
    } catch (requestError) {
      setError(getUserFriendlyError(requestError))
      return undefined
    } finally {
      setBusyAction('')
    }
  }, [])

  const createSimulation = useCallback(() => runAction('create', async () => {
    const result = await ignisService.createSimulation(config)
    setSnapshot(result)
    setScenarios([])
    setSelectedCells([])
    setSelectionEnabled(false)
    return result
  }), [config, runAction])

  const startSimulation = useCallback(() => {
    if (!simulationId) return
    return runAction('start', async () => {
      const result = await ignisService.startSimulation(simulationId, speed)
      setSnapshot(result)
      return result
    })
  }, [runAction, simulationId, speed])

  const pauseSimulation = useCallback(() => {
    if (!simulationId) return
    return runAction('pause', async () => {
      const result = await ignisService.pauseSimulation(simulationId)
      setSnapshot(result)
      return result
    })
  }, [runAction, simulationId])

  const resumeSimulation = useCallback(() => {
    if (!simulationId) return
    return runAction('resume', async () => {
      const result = await ignisService.resumeSimulation(simulationId, speed)
      setSnapshot(result)
      return result
    })
  }, [runAction, simulationId, speed])

  const resetSimulation = useCallback(() => {
    if (!simulationId) return
    return runAction('reset', async () => {
      const result = await ignisService.resetSimulation(simulationId)
      setSnapshot(result)
      setSelectedCells([])
      setSelectionEnabled(false)
      return result
    })
  }, [runAction, simulationId])

  const toggleSuppressionCell = useCallback(({ row, col }) => {
    setSelectedCells((current) => {
      if (current.some((cell) => cell.row === row && cell.col === col)) return current
      return [...current, { row, col }]
    })
  }, [])

  const deploySuppression = useCallback(() => {
    if (!simulationId || !selectedCells.length) return
    return runAction('suppress', async () => {
      const result = await ignisService.deploySuppression(
        simulationId,
        selectedCells,
        suppressionEffectiveness,
      )
      setSnapshot(result)
      setSelectedCells([])
      setSelectionEnabled(false)
      return result
    })
  }, [runAction, selectedCells, simulationId, suppressionEffectiveness])

  const runScenarioComparison = useCallback(async () => {
    if (!simulationId) return
    setScenarioLoading(true)
    setError(null)
    try {
      const result = await ignisService.runScenarios(simulationId)
      setScenarios(result)
    } catch (requestError) {
      setError(getUserFriendlyError(requestError))
    } finally {
      setScenarioLoading(false)
    }
  }, [simulationId])

  useEffect(() => {
    if (!simulationId) return undefined
    const controller = new AbortController()
    let active = true

    ignisService.getScenarios(simulationId, { signal: controller.signal })
      .then((result) => {
        if (active) setScenarios(result)
      })
      .catch((requestError) => {
        if (active && !controller.signal.aborted) {
          setError(getUserFriendlyError(requestError))
        }
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [simulationId])

  useEffect(() => {
    if (!simulationId || simulationStatus !== 'running') return undefined
    const controller = new AbortController()
    const timer = setTimeout(() => {
      ignisService.setSimulationSpeed(simulationId, speed, { signal: controller.signal })
        .then(setSnapshot)
        .catch((requestError) => {
          if (!controller.signal.aborted) setError(getUserFriendlyError(requestError))
        })
    }, 350)

    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [simulationId, simulationStatus, speed])

  return (
    <div className="mx-auto max-w-[1600px] space-y-5 pb-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.22em] text-emerald-400">
            <span className="h-px w-5 bg-emerald-400" />
            IGNIS · Research prototype
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-white">Wildfire Simulation</h1>
          <p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-400">
            Explore stochastic cell-to-cell spread under illustrative weather, fuel, and suppression assumptions.
            This is not a real-world forecast or emergency-response system.
          </p>
        </div>
        <div className="flex items-center gap-2 rounded-xl border border-slate-800 bg-slate-900/70 px-3 py-2 text-xs">
          <span
            className={`h-2 w-2 rounded-full ${
              backendStatus === 'online'
                ? 'bg-emerald-400'
                : backendStatus === 'checking'
                  ? 'bg-amber-400'
                  : 'bg-rose-400'
            }`}
          />
          <span className="text-slate-300">Backend {backendStatus}</span>
          <Radio className={`ml-2 h-3.5 w-3.5 ${socket.status === 'connected' ? 'text-emerald-400' : 'text-slate-600'}`} />
          <span className="text-slate-500">Live {socket.status}</span>
        </div>
      </header>

      {backendStatus === 'offline' && (
        <div role="status" className="rounded-xl border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-xs text-amber-200">
          Backend connection unavailable{backendError ? `: ${backendError}` : '. Start the API server to run simulations.'}
        </div>
      )}
      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/5 px-4 py-3 text-xs text-rose-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <SimulationControls
        config={config}
        onConfigChange={setConfig}
        status={simulationStatus}
        speed={speed}
        onSpeedChange={setSpeed}
        onCreate={createSimulation}
        onStart={startSimulation}
        onPause={pauseSimulation}
        onResume={resumeSimulation}
        onReset={resetSimulation}
        busy={Boolean(busyAction)}
        simulationId={simulationId}
      />

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="space-y-5">
          <FireVisualization
            fireStateGrid={snapshot?.fireStateGrid || []}
            fireIntensityGrid={snapshot?.fireIntensityGrid || []}
            selectedCells={selectedCells}
            selectionEnabled={selectionEnabled}
            onSelectCell={toggleSuppressionCell}
          />
          <SuppressionTools
            selectionEnabled={selectionEnabled}
            onToggleSelection={() => setSelectionEnabled((selected) => !selected)}
            selectedCount={selectedCells.length}
            effectiveness={suppressionEffectiveness}
            onEffectivenessChange={setSuppressionEffectiveness}
            resourcesAvailable={metrics.resource_units_available || 0}
            onDeploy={deploySuppression}
            disabled={!simulationId || Boolean(busyAction)}
          />
        </div>
        <MetricsPanel metrics={metrics} status={simulationStatus} />
      </div>

      <Suspense
        fallback={
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 text-xs text-slate-500">
            Loading comparison charts…
          </div>
        }
      >
        <ScenarioComparison
          scenarios={scenarios}
          onRun={runScenarioComparison}
          loading={scenarioLoading}
          disabled={!simulationId || Boolean(busyAction)}
        />
      </Suspense>
      <p className="text-center text-[10px] leading-relaxed text-slate-600">
        Assumptions are intentionally simplified for research exploration. Do not use these results to make operational or safety decisions.
      </p>
    </div>
  )
}
