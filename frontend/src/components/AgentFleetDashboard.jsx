const COLORS = { firefighter: '#fb923c', drone: '#38bdf8', rescue: '#34d399' }

/**
 * Virtual fleet view; select the map to add or remove a blocked cell.
 */
export function AgentFleetDashboard({ state = {}, onToggleHazard, selectedHazard = false }) {
  const blocked = new Set((state.grid?.blocked_cells || []).map(([row, col]) => `${row},${col}`))
  const agents = state.agents || []
  const tasks = state.tasks || []
  const active = tasks.filter((task) => ['assigned', 'replanned', 'arrived'].includes(task.status))
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h2 className="text-sm font-semibold text-slate-100">Virtual agent field</h2><p className="mt-1 text-[10px] text-slate-500">Click a cell to toggle an obstacle. Hazard data is manually supplied.</p></div>
        <span className={`rounded-full border px-2 py-1 text-[9px] ${selectedHazard ? 'border-amber-400/40 text-amber-200' : 'border-slate-700 text-slate-400'}`}>{selectedHazard ? 'Hazard editor active' : 'Grid planning'}</span>
      </div>
      <div className="mx-auto mt-4 aspect-square w-full max-w-[560px] overflow-hidden rounded-xl border border-slate-700 bg-slate-950">
        <svg viewBox="0 0 20 20" className="h-full w-full" role="img" aria-label="Virtual agent map">
          {[...Array(20)].map((_, index) => <g key={index}><path d={`M ${index} 0 V 20 M 0 ${index} H 20`} stroke="#1e293b" strokeWidth="0.025" /></g>)}
          {[...blocked].map((cell) => {
            const [row, col] = cell.split(',').map(Number)
            return <rect key={cell} x={col} y={row} width="1" height="1" fill="#7f1d1d" stroke="#f87171" strokeWidth="0.04" onClick={() => onToggleHazard?.(row, col)} className="cursor-pointer" />
          })}
          {active.map((task) => <rect key={task.id} x={task.target[1] + 0.25} y={task.target[0] + 0.25} width="0.5" height="0.5" fill="#facc15" />)}
          {agents.map((agent) => <g key={agent.id}>
            {agent.path?.length > 1 && <polyline points={agent.path.map(([row, col]) => `${col + 0.5},${row + 0.5}`).join(' ')} fill="none" stroke={COLORS[agent.kind]} strokeWidth="0.07" strokeDasharray="0.12 0.1" />}
            <circle cx={agent.position[1] + 0.5} cy={agent.position[0] + 0.5} r="0.32" fill={COLORS[agent.kind]} stroke="#f8fafc" strokeWidth="0.05" />
            <text x={agent.position[1] + 0.5} y={agent.position[0] + 0.16} textAnchor="middle" fill="#0f172a" fontSize="0.24" fontWeight="bold">{agent.kind === 'firefighter' ? 'F' : agent.kind === 'drone' ? 'D' : 'R'}</text>
          </g>)}
        </svg>
      </div>
      <div className="mt-3 flex flex-wrap gap-3 text-[10px] text-slate-400">
        {Object.entries(COLORS).map(([kind, color]) => <span className="flex items-center gap-1" key={kind}><i className="h-2 w-2 rounded-full" style={{ backgroundColor: color }} />{kind}</span>)}
        <span className="flex items-center gap-1"><i className="h-2 w-2 bg-red-800" />blocked cell</span>
      </div>
      <p className="mt-3 text-[10px] text-amber-300">Virtual planning only — no physical vehicles, teams, radios, or emergency services are connected.</p>
    </section>
  )
}
