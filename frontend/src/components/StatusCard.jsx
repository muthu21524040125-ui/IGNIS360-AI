/**
 * System status tile with a loading skeleton for future live data.
 *
 * @param {{
 *   label: string,
 *   value: string,
 *   detail: string,
 *   tone?: 'emerald' | 'amber' | 'blue' | 'slate',
 *   loading?: boolean,
 *   icon: import('react').ComponentType<{ className?: string, 'aria-hidden'?: boolean }>
 * }} props
 */
export function StatusCard({ label, value, detail, tone = 'emerald', loading = false, icon: Icon }) {
  const tones = {
    emerald: 'border-emerald-400/20 bg-emerald-400/10 text-emerald-400',
    amber: 'border-amber-400/20 bg-amber-400/10 text-amber-400',
    blue: 'border-blue-400/20 bg-blue-400/10 text-blue-400',
    slate: 'border-slate-500/30 bg-slate-500/10 text-slate-300',
  }

  return (
    <article className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 transition duration-300 hover:border-slate-700 hover:bg-slate-900">
      <div className="flex items-start justify-between gap-3">
        <div className={`grid h-10 w-10 place-items-center rounded-xl border ${tones[tone]}`}>
          <Icon className="h-5 w-5" aria-hidden={true} />
        </div>
        <span className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">{label}</span>
      </div>
      {loading ? (
        <div className="mt-5 space-y-2" aria-busy="true" aria-live="polite">
          <div className="h-7 w-32 animate-pulse rounded bg-slate-800" />
          <div className="h-4 w-full animate-pulse rounded bg-slate-800/80" />
        </div>
      ) : (
        <>
          <p className="mt-5 text-xl font-semibold text-slate-50">{value}</p>
          <p className="mt-1 text-sm text-slate-400">{detail}</p>
        </>
      )}
    </article>
  )
}
