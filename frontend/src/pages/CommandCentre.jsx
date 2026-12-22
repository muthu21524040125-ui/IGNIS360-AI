import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  ChevronRight,
  Database,
  Flame,
  Leaf,
  Server,
  ShieldCheck,
  Sparkles,
  Trees,
} from 'lucide-react'
import { StatusCard } from '../components/StatusCard'
import { useRealtime } from '../hooks/useRealtime'
import { useAppContext } from '../context/AppContext'
import mlService from '../services/mlService'
import agentService from '../services/agentService'
import { getUserFriendlyError } from '../services/api'

/**
 * Primary landing view for IGNIS 360 AI.
 */
export default function CommandCentre() {
  const realtime = useRealtime({ channel: 'command', enabled: false })
  const { backendStatus, backendError, backendCheckedAt } = useAppContext()
  const [inventory, setInventory] = useState({ readyModels: null, openMissions: null })
  const [inventoryError, setInventoryError] = useState('')
  const [demoTick, setDemoTick] = useState(0)

  useEffect(() => {
    const timer = window.setInterval(() => setDemoTick((value) => (value + 1) % 360), 700)
    return () => window.clearInterval(timer)
  }, [])

  const demoTracks = useMemo(() => {
    const phase = (demoTick / 360) * Math.PI * 2
    return [
      { cx: 31 + Math.cos(phase) * 7, cy: 58 + Math.sin(phase * 1.4) * 5, color: '#34d399' },
      { cx: 67 + Math.cos(phase * 0.8 + 1) * 8, cy: 42 + Math.sin(phase) * 7, color: '#38bdf8' },
      { cx: 54 + Math.cos(phase * 1.3 + 2) * 5, cy: 69 + Math.sin(phase * 0.7) * 4, color: '#fbbf24' },
    ]
  }, [demoTick])

  useEffect(() => {
    if (backendStatus !== 'online') return undefined
    const controller = new AbortController()
    Promise.all([
      mlService.getModels({ signal: controller.signal }),
      agentService.getAgentStatus({ signal: controller.signal }),
    ]).then(([modelResult, agentResult]) => {
      if (controller.signal.aborted) return
      setInventory({
        readyModels: (modelResult.models || []).filter((model) => model.status === 'ready').length,
        openMissions: (agentResult.tasks || []).filter((task) =>
          ['assigned', 'replanned', 'arrived'].includes(task.status),
        ).length,
      })
      setInventoryError('')
    }).catch((error) => {
      if (!controller.signal.aborted) setInventoryError(getUserFriendlyError(error))
    })
    return () => controller.abort()
  }, [backendStatus])

  const activity = [
    { time: 'IGNIS', title: 'Seeded fire simulation available', detail: 'Run and review a qualitative, non-forecast wildfire scenario.' },
    { time: 'WILDTRACE', title: 'Wildlife and acoustic workflows connected', detail: 'Local model weights and reviewed call templates are optional prerequisites.' },
    { time: 'Discovery', title: 'Novelty and behavior review enabled', detail: 'Unsupervised results are temporary research flags, not taxonomic claims.' },
    { time: 'Operations', title: 'Virtual agent coordination enabled', detail: 'No physical devices or emergency dispatch systems are connected.' },
  ]
  const stats = [
    { label: 'Workspaces', value: '15', hint: 'Registered routes', tone: 'text-emerald-400' },
    { label: 'Live sensors', value: '0', hint: 'No feeds connected', tone: 'text-amber-400' },
    { label: 'Ready models', value: inventory.readyModels ?? '—', hint: 'Local trained artifacts', tone: 'text-blue-400' },
    { label: 'Open missions', value: inventory.openMissions ?? '—', hint: 'Virtual tasks only', tone: 'text-slate-200' },
  ]

  return (
    <div className="mx-auto max-w-6xl animate-fade-in space-y-8">
      <section className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-emerald-400">
            Eco-intelligence platform
          </p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-white md:text-4xl">
            Command Centre
          </h2>
          <p className="mt-2 max-w-xl text-sm leading-6 text-slate-400">
            Predict Fire. Discover Nature. Protect Life. A unified virtual command environment for
            wildfire, wildlife, and ecosystem intelligence.
          </p>
        </div>
        <div className="flex items-center gap-2 rounded-full border border-slate-800 bg-slate-900 px-4 py-2 text-xs text-slate-400">
          <Sparkles className="h-3.5 w-3.5 text-amber-400" aria-hidden="true" />
          Channel {realtime.status} · no live feeds
        </div>
      </section>

      <section aria-labelledby="status-heading">
        <h3 id="status-heading" className="sr-only">
          System status
        </h3>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          <StatusCard
            label="Backend"
            value={backendStatus === 'online' ? 'Connected' : backendStatus === 'checking' ? 'Checking' : 'Offline'}
            detail={backendStatus === 'online'
              ? `FastAPI health confirmed${backendCheckedAt ? ` at ${backendCheckedAt.toLocaleTimeString()}` : ''}.`
              : backendError || 'Waiting for the local API health check.'}
            tone={backendStatus === 'online' ? 'emerald' : backendStatus === 'offline' ? 'amber' : 'blue'}
            icon={Server}
          />
          <StatusCard
            label="Database"
            value={backendStatus === 'online' ? 'SQLite ready' : 'Unavailable'}
            detail="Local database; no production data is loaded."
            tone="blue"
            icon={Database}
          />
          <StatusCard
            label="Services"
            value="Prototype modules"
            detail="Fire simulation, local media analysis, discovery, and virtual agents are connected."
            tone="amber"
            icon={Activity}
          />
        </div>
      </section>

      <section aria-labelledby="stats-heading">
        <div className="mb-4 flex items-center justify-between">
          <h3 id="stats-heading" className="text-sm font-semibold text-slate-200">
            Quick stats
          </h3>
          <span className="flex items-center gap-1 text-[11px] uppercase tracking-[0.16em] text-slate-500">
            <ShieldCheck className="h-3.5 w-3.5" /> {inventoryError || 'No live sensor feeds'}
          </span>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {stats.map((stat) => (
            <article
              key={stat.label}
              className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 transition hover:border-slate-700"
            >
              <p className="text-[11px] uppercase tracking-[0.16em] text-slate-500">{stat.label}</p>
              <p className={`mt-3 text-3xl font-semibold ${stat.tone}`}>{stat.value}</p>
              <p className="mt-1 text-sm text-slate-400">{stat.hint}</p>
            </article>
          ))}
        </div>
      </section>

      <section aria-labelledby="demo-visual-heading">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-violet-400">Animated demonstration</p>
            <h3 id="demo-visual-heading" className="mt-1 text-sm font-semibold text-slate-200">Virtual mission panorama</h3>
          </div>
          <span className="rounded-full border border-violet-400/20 bg-violet-400/5 px-3 py-1 text-[10px] text-violet-200">
            Generated locally · no live sensors
          </span>
        </div>

        <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-[1.15fr_0.85fr]">
          <article className="relative min-h-[320px] overflow-hidden rounded-2xl border border-slate-800 bg-slate-950 p-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-[10px] uppercase tracking-wider text-slate-500">Orchestration theater</p>
                <h4 className="mt-1 text-sm font-semibold text-slate-100">Fire–wildlife–agent convergence</h4>
              </div>
              <span className="font-mono text-[10px] text-emerald-400">T+{String(demoTick).padStart(3, '0')}</span>
            </div>
            <svg
              viewBox="0 0 100 78"
              className="mt-3 h-[250px] w-full rounded-xl border border-slate-800 bg-[radial-gradient(circle_at_56%_58%,#1e293b,#020617_68%)]"
              role="img"
              aria-label="Synthetic animated convergence of wildfire, wildlife, and virtual agents"
            >
              <defs>
                <pattern id="demo-grid" width="5" height="5" patternUnits="userSpaceOnUse">
                  <path d="M 5 0 L 0 0 0 5" fill="none" stroke="#1e293b" strokeWidth="0.18" />
                </pattern>
                <radialGradient id="demo-fire">
                  <stop offset="0" stopColor="#fef08a" />
                  <stop offset="0.25" stopColor="#fb923c" />
                  <stop offset="0.65" stopColor="#ef4444" />
                  <stop offset="1" stopColor="#450a0a" stopOpacity="0" />
                </radialGradient>
              </defs>
              <rect width="100" height="78" fill="url(#demo-grid)" />
              {Array.from({ length: 18 }, (_, index) => (
                <circle
                  key={index}
                  cx={(index * 17 + demoTick * 0.12) % 100}
                  cy={8 + ((index * 29) % 64)}
                  r={0.45 + (index % 3) * 0.16}
                  fill={index % 4 === 0 ? '#38bdf8' : '#10b981'}
                  fillOpacity="0.5"
                />
              ))}
              <circle cx="58" cy="48" r={12 + Math.sin(demoTick * 0.12) * 1.4} fill="url(#demo-fire)" fillOpacity="0.82" />
              <circle cx="58" cy="48" r="18" fill="none" stroke="#fb7185" strokeDasharray="1.5 2" strokeWidth="0.35" />
              {demoTracks.map((track, index) => (
                <g key={track.color}>
                  <circle cx={track.cx} cy={track.cy} r="2.1" fill={track.color} fillOpacity="0.14" stroke={track.color} strokeWidth="0.35" />
                  <circle cx={track.cx} cy={track.cy} r="0.75" fill={track.color} />
                  <text x={track.cx + 2.5} y={track.cy + 0.7} fill="#cbd5e1" fontSize="2.2">
                    {index === 0 ? 'WILD' : index === 1 ? 'DRONE' : 'TEAM'}
                  </text>
                </g>
              ))}
              <path d="M 12 66 C 24 60, 31 57, 42 52" fill="none" stroke="#38bdf8" strokeDasharray="2 1.5" strokeWidth="0.55" />
              <path d="M 88 18 C 78 25, 73 31, 67 39" fill="none" stroke="#34d399" strokeDasharray="2 1.5" strokeWidth="0.55" />
              <circle cx="12" cy="66" r="1.2" fill="#38bdf8" />
              <circle cx="88" cy="18" r="1.2" fill="#34d399" />
            </svg>
            <div className="absolute bottom-7 left-7 flex gap-3 text-[9px] text-slate-400">
              <span>Fire proxy</span><span>Wildlife track</span><span>Virtual route</span>
            </div>
          </article>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-1">
            <article className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-500">Thermal signature</p>
                  <h4 className="mt-1 text-sm font-semibold text-slate-100">Spectral anomaly scan</h4>
                </div>
                <span className="h-2 w-2 animate-pulse rounded-full bg-orange-400" />
              </div>
              <div className="mt-3 grid h-24 grid-cols-12 items-end gap-1 rounded-xl border border-slate-800 bg-slate-950 px-3 py-2">
                {Array.from({ length: 48 }, (_, index) => {
                  const height = 18 + ((index * 19 + demoTick * 3) % 72)
                  const hot = index % 12 === 7 || index % 19 === 12
                  return (
                    <span
                      key={index}
                      className="block w-full rounded-sm"
                      style={{
                        height: `${height}%`,
                        background: hot ? '#fb923c' : `rgba(56,189,248,${0.25 + (index % 5) * 0.11})`,
                        boxShadow: hot ? '0 0 10px rgba(251,146,60,.45)' : 'none',
                      }}
                    />
                  )
                })}
              </div>
              <div className="mt-3 flex justify-between text-[10px] text-slate-500">
                <span>780 nm</span><span>Synthetic candidate bands</span><span>1250 nm</span>
              </div>
            </article>

            <article className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-500">Acoustic field</p>
                  <h4 className="mt-1 text-sm font-semibold text-slate-100">Sonogram activity</h4>
                </div>
                <span className="text-[10px] text-sky-400">8.2 kHz</span>
              </div>
              <svg viewBox="0 0 100 42" className="mt-3 h-24 w-full rounded-xl border border-slate-800 bg-slate-950" role="img" aria-label="Synthetic animated acoustic spectrogram">
                {Array.from({ length: 32 }, (_, index) => (
                  <rect
                    key={index}
                    x={index * 3.15}
                    y={5 + ((index * 7 + demoTick) % 24)}
                    width="2.2"
                    height={4 + ((index * 11 + demoTick) % 20)}
                    rx="1"
                    fill={index % 5 === demoTick % 5 ? '#22d3ee' : '#0ea5e9'}
                    fillOpacity={0.25 + (index % 4) * 0.16}
                  />
                ))}
                <path d={`M 0 ${24 + Math.sin(demoTick * 0.08) * 5} C 22 ${12 + Math.sin(demoTick * 0.13) * 4}, 52 ${32 - Math.sin(demoTick * 0.1) * 8}, 100 ${18 + Math.cos(demoTick * 0.1) * 6}`} fill="none" stroke="#67e8f9" strokeWidth="0.8" />
              </svg>
              <p className="mt-2 text-[10px] text-slate-500">Synthetic signal texture · not a species call classification</p>
            </article>
          </div>
        </div>

        <div className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1.3fr)_minmax(20rem,.7fr)]">
          <article className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-[10px] uppercase tracking-[0.16em] text-slate-500">Synthetic incident telemetry</p>
                <h4 className="mt-1 text-sm font-semibold text-slate-100">North Ridge · demo scenario 04</h4>
              </div>
              <span className="rounded-full border border-amber-400/20 bg-amber-400/5 px-2.5 py-1 text-[10px] text-amber-200">
                Elevated review state
              </span>
            </div>

            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {[
                ['Wind', '18 km/h', 'NE', 'text-sky-300'],
                ['Relative humidity', '31%', 'Drying', 'text-amber-300'],
                ['Thermal candidates', '04', 'Review', 'text-orange-300'],
                ['Wildlife tracks', '12', 'Synthetic', 'text-emerald-300'],
              ].map(([label, value, detail, tone]) => (
                <div key={label} className="rounded-xl border border-slate-800 bg-slate-950 p-3">
                  <p className="text-[9px] uppercase tracking-wider text-slate-500">{label}</p>
                  <div className="mt-2 flex items-end justify-between gap-2">
                    <strong className="text-xl text-slate-100">{value}</strong>
                    <span className={`pb-0.5 text-[9px] ${tone}`}>{detail}</span>
                  </div>
                </div>
              ))}
            </div>

            <div className="mt-4 grid gap-3 md:grid-cols-3">
              {[
                ['Canopy cover', 68, '#34d399'],
                ['Terrain slope', 42, '#38bdf8'],
                ['Fuel dryness', 76, '#fb923c'],
              ].map(([label, value, color]) => (
                <label key={label} className="rounded-xl bg-slate-950 px-3 py-3 text-[10px] text-slate-400">
                  <span className="mb-2 flex justify-between"><span>{label}</span><span className="font-mono text-slate-200">{value}%</span></span>
                  <span className="block h-1.5 overflow-hidden rounded-full bg-slate-800">
                    <span className="block h-full rounded-full" style={{ width: `${value}%`, backgroundColor: color }} />
                  </span>
                </label>
              ))}
            </div>
          </article>

          <article className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-[10px] uppercase tracking-[0.16em] text-slate-500">Scenario timeline</p>
                <h4 className="mt-1 text-sm font-semibold text-slate-100">Recent demo events</h4>
              </div>
              <span className="font-mono text-[9px] text-slate-500">UTC−05:30</span>
            </div>
            <ol className="mt-4 space-y-3">
              {[
                ['23:34:20', 'Thermal candidate cluster', 'Orange review queue', 'text-orange-300'],
                ['23:32:48', 'Wildlife route changed', 'Green synthetic track', 'text-emerald-300'],
                ['23:31:11', 'Drone corridor updated', 'Blue virtual route', 'text-sky-300'],
                ['23:29:52', 'Fire proxy advanced', 'Amber uncertainty band', 'text-amber-300'],
              ].map(([time, title, detail, tone]) => (
                <li key={time} className="grid grid-cols-[4.2rem_1fr] gap-3 border-b border-slate-800 pb-3 last:border-0 last:pb-0">
                  <time className="font-mono text-[9px] text-slate-500">{time}</time>
                  <div>
                    <p className="text-xs text-slate-200">{title}</p>
                    <p className={`mt-1 text-[9px] ${tone}`}>{detail}</p>
                  </div>
                </li>
              ))}
            </ol>
          </article>
        </div>
      </section>

      <section className="grid gap-4 lg:grid-cols-5">
        <article className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 lg:col-span-3">
          <h3 className="text-sm font-semibold text-slate-100">Connected capabilities</h3>
          <ol className="mt-5 space-y-4">
            {activity.map((item) => (
              <li key={item.title} className="flex gap-4 border-b border-slate-800/80 pb-4 last:border-0 last:pb-0">
                <span className="w-20 shrink-0 text-[11px] uppercase tracking-wide text-slate-500">{item.time}</span>
                <div>
                  <p className="text-sm font-medium text-slate-200">{item.title}</p>
                  <p className="text-sm text-slate-400">{item.detail}</p>
                </div>
              </li>
            ))}
          </ol>
        </article>

        <article className="flex flex-col justify-between rounded-2xl border border-emerald-400/20 bg-gradient-to-br from-emerald-400/10 via-slate-900 to-slate-900 p-6 lg:col-span-2">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-emerald-400">Next steps</p>
            <h3 className="mt-2 text-xl font-semibold text-white">Open a workspace</h3>
            <p className="mt-2 text-sm leading-6 text-slate-400">
              Review connected prototype workflows. Model and media inference depends on local reference data and artifacts.
            </p>
          </div>
          <div className="mt-6 grid gap-2">
            <Link
              to="/forest"
              className="group flex items-center justify-between rounded-xl border border-slate-700 bg-slate-950/40 px-4 py-3 text-sm text-slate-200 transition hover:border-emerald-400/40 hover:text-white"
            >
              <span className="flex items-center gap-2">
                <Trees className="h-4 w-4 text-emerald-400" /> Forest Digital Twin
              </span>
              <ChevronRight className="h-4 w-4 transition group-hover:translate-x-0.5" />
            </Link>
            <Link
              to="/simulation"
              className="group flex items-center justify-between rounded-xl border border-slate-700 bg-slate-950/40 px-4 py-3 text-sm text-slate-200 transition hover:border-amber-400/40 hover:text-white"
            >
              <span className="flex items-center gap-2">
                <Flame className="h-4 w-4 text-amber-400" /> Wildfire Simulation
              </span>
              <ChevronRight className="h-4 w-4 transition group-hover:translate-x-0.5" />
            </Link>
            <Link
              to="/wildlife"
              className="group flex items-center justify-between rounded-xl border border-slate-700 bg-slate-950/40 px-4 py-3 text-sm text-slate-200 transition hover:border-blue-400/40 hover:text-white"
            >
              <span className="flex items-center gap-2">
                <Leaf className="h-4 w-4 text-blue-400" /> Wildlife Recognition
              </span>
              <ChevronRight className="h-4 w-4 transition group-hover:translate-x-0.5" />
            </Link>
          </div>
        </article>
      </section>
    </div>
  )
}
