const VEGETATION_OPTIONS = [
  ['grassland', 'Grassland'],
  ['shrubland', 'Shrubland'],
  ['forest', 'Forest'],
  ['wetland', 'Wetland'],
  ['bare', 'Bare / low fuel'],
]

const WIND_DIRECTIONS = [
  [0, 'N'], [45, 'NE'], [90, 'E'], [135, 'SE'],
  [180, 'S'], [225, 'SW'], [270, 'W'], [315, 'NW'],
]

function NumberField({ label, value, min, max, step = 1, onChange, suffix }) {
  return (
    <label className="block text-xs text-slate-400">
      <span className="mb-1.5 block">{label}</span>
      <span className="flex items-center rounded-lg border border-slate-700 bg-slate-950 px-3 focus-within:border-emerald-500/60">
        <input
          className="w-full bg-transparent py-2 text-sm text-slate-100 outline-none"
          type="number"
          value={value}
          min={min}
          max={max}
          step={step}
          onChange={(event) => onChange(Number(event.target.value))}
        />
        {suffix && <span className="pl-2 text-[10px] text-slate-500">{suffix}</span>}
      </span>
    </label>
  )
}

function RangeField({ label, value, min, max, step = 1, suffix, onChange }) {
  return (
    <label className="block text-xs text-slate-400">
      <span className="mb-2 flex justify-between gap-3">
        <span>{label}</span>
        <span className="font-mono text-slate-300">{value}{suffix}</span>
      </span>
      <input
        className="w-full accent-emerald-400"
        type="range"
        value={value}
        min={min}
        max={max}
        step={step}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </label>
  )
}

/**
 * Environment inputs and simulation lifecycle controls.
 */
export function SimulationControls({
  config,
  onConfigChange,
  status,
  speed,
  onSpeedChange,
  onCreate,
  onStart,
  onPause,
  onResume,
  onReset,
  busy = false,
  simulationId,
}) {
  const update = (key) => (value) => onConfigChange({ ...config, [key]: value })
  const isRunning = status === 'running'
  const isPaused = status === 'paused'

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 shadow-xl">
      <div className="mb-5 flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-emerald-400">Research prototype</p>
          <h2 className="mt-1 text-lg font-semibold text-white">Simulation controls</h2>
          <p className="mt-1 max-w-2xl text-xs leading-relaxed text-slate-400">
            Qualitative cellular-automaton experiment only. Not an operational forecast or response tool.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => void onCreate()}
            disabled={busy || isRunning}
            className="rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium text-slate-200 transition hover:border-emerald-400/50 hover:text-white disabled:cursor-not-allowed disabled:opacity-50"
          >
            {simulationId ? 'Apply settings / New run' : 'Create simulation'}
          </button>
          {!isRunning && !isPaused && (
            <button
              type="button"
              onClick={() => void onStart()}
              disabled={busy || !simulationId}
              className="rounded-lg bg-emerald-500 px-3 py-2 text-xs font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Start
            </button>
          )}
          {isRunning && (
            <button
              type="button"
              onClick={() => void onPause()}
              disabled={busy}
              className="rounded-lg bg-amber-400 px-3 py-2 text-xs font-semibold text-slate-950 transition hover:bg-amber-300 disabled:opacity-50"
            >
              Pause
            </button>
          )}
          {isPaused && (
            <button
              type="button"
              onClick={() => void onResume()}
              disabled={busy}
              className="rounded-lg bg-emerald-500 px-3 py-2 text-xs font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
            >
              Resume
            </button>
          )}
          <button
            type="button"
            onClick={() => void onReset()}
            disabled={busy || !simulationId}
            className="rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium text-slate-300 transition hover:border-rose-400/50 hover:text-white disabled:cursor-not-allowed disabled:opacity-50"
          >
            Reset
          </button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="grid grid-cols-2 gap-3">
          <NumberField
            label="Ignition row"
            value={config.ignition_row}
            min={0}
            max={config.rows - 1}
            onChange={update('ignition_row')}
          />
          <NumberField
            label="Ignition column"
            value={config.ignition_col}
            min={0}
            max={config.cols - 1}
            onChange={update('ignition_col')}
          />
        </div>
        <div className="grid grid-cols-2 gap-3">
          <NumberField
            label="Wind speed"
            value={config.wind_speed_mps}
            min={0}
            max={100}
            step={0.5}
            suffix="m/s"
            onChange={update('wind_speed_mps')}
          />
          <label className="block text-xs text-slate-400">
            <span className="mb-1.5 block">Wind direction</span>
            <select
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-[9px] text-sm text-slate-100"
              value={config.wind_direction_degrees}
              onChange={(event) => update('wind_direction_degrees')(Number(event.target.value))}
            >
              {WIND_DIRECTIONS.map(([degrees, compass]) => (
                <option key={degrees} value={degrees}>{compass} · {degrees}°</option>
              ))}
            </select>
          </label>
        </div>
        <RangeField
          label="Relative humidity"
          value={config.relative_humidity_percent}
          min={0}
          max={100}
          suffix="%"
          onChange={update('relative_humidity_percent')}
        />
        <RangeField
          label="Temperature"
          value={config.temperature_celsius}
          min={-10}
          max={60}
          suffix="°C"
          onChange={update('temperature_celsius')}
        />
        <label className="block text-xs text-slate-400">
          <span className="mb-1.5 block">Vegetation condition</span>
          <select
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            value={config.vegetation_type}
            onChange={(event) => update('vegetation_type')(event.target.value)}
          >
            {VEGETATION_OPTIONS.map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>
        <RangeField
          label="Vegetation density"
          value={Math.round(config.vegetation_density * 100)}
          min={0}
          max={100}
          suffix="%"
          onChange={(value) => update('vegetation_density')(value / 100)}
        />
        <RangeField
          label="Playback speed"
          value={speed}
          min={0.5}
          max={4}
          step={0.5}
          suffix="×"
          onChange={onSpeedChange}
        />
        <div className="flex items-end text-xs text-slate-500">
          {simulationId ? `Simulation #${simulationId} · ${status}` : 'No simulation created'}
        </div>
      </div>
    </section>
  )
}
