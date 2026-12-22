import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'

/**
 * 404 view for unknown dashboard routes.
 */
export default function NotFound() {
  return (
    <div className="mx-auto flex min-h-[60vh] max-w-lg flex-col items-center justify-center text-center animate-fade-in">
      <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-amber-400">404</p>
      <h2 className="mt-3 text-3xl font-semibold text-white">Workspace not found</h2>
      <p className="mt-3 text-sm leading-6 text-slate-400">
        That route is not part of the IGNIS 360 AI foundation. Return to Command Centre to continue.
      </p>
      <Link
        to="/"
        className="mt-8 inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400"
      >
        <Compass className="h-4 w-4" aria-hidden="true" />
        Back to Command Centre
      </Link>
    </div>
  )
}
