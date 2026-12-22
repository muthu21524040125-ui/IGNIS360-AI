import { useMemo, useState } from 'react'

/**
 * Track list with species filtering and extrapolated next-position candidates.
 */
export function MovementTracker({ tracks = [] }) {
  const [selectedSpecies, setSelectedSpecies] = useState('all')
  const species = useMemo(() => [...new Set(tracks.map((track) => track.species))].sort(), [tracks])
  const visibleTracks = tracks.filter(
    (track) => selectedSpecies === 'all' || track.species === selectedSpecies,
  )

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Movement tracks</h2>
          <p className="mt-1 text-xs text-slate-500">Nearest-neighbor association · extrapolations are candidates</p>
        </div>
        <select className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-2 text-xs text-slate-200" value={selectedSpecies} onChange={(event) => setSelectedSpecies(event.target.value)}>
          <option value="all">All species</option>
          {species.map((name) => <option value={name} key={name}>{name}</option>)}
        </select>
      </div>
      <div className="mt-3 max-h-80 space-y-2 overflow-auto">
        {visibleTracks.length ? visibleTracks.map((track) => {
          const vector = track.summary?.movement_vector
          const prediction = track.summary?.predicted_next_position
          return (
            <article className="rounded-xl border border-slate-800 bg-slate-950 p-3" key={track.id}>
              <div className="flex items-center justify-between gap-3">
                <strong className="text-xs text-slate-100">{track.species}</strong>
                <span className="font-mono text-[10px] text-slate-500">{track.positions?.length || 0} positions</span>
              </div>
              <div className="mt-2 grid grid-cols-2 gap-2 text-[11px] text-slate-400">
                <span>Speed: {vector ? `${vector.speed.toFixed(3)} coordinate units/sec` : 'Not enough points'}</span>
                <span>Direction: {vector ? `${vector.direction_degrees.toFixed(0)}°` : '—'}</span>
                <span>Next point: {prediction ? `${prediction.x.toFixed(1)}, ${prediction.y.toFixed(1)}` : 'Unavailable'}</span>
                <span>Behavior: {track.summary?.behavior_candidate || 'unclassified'}</span>
              </div>
            </article>
          )
        }) : <p className="rounded-lg bg-slate-950 p-4 text-xs text-slate-500">No tracks with usable map coordinates.</p>}
      </div>
    </section>
  )
}
