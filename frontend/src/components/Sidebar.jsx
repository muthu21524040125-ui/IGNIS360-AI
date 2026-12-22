import { NavLink } from 'react-router-dom'
import { Activity, Flame, X } from 'lucide-react'
import { navigation } from '../navigation'

/**
 * Primary navigation drawer. Fixed on desktop, overlay on mobile.
 *
 * @param {{
 *   open: boolean,
 *   onClose: () => void
 * }} props
 */
export function Sidebar({ open, onClose }) {
  return (
    <>
      <button
        type="button"
        aria-label="Close navigation"
        className={`fixed inset-0 z-40 bg-slate-950/70 backdrop-blur-sm transition-opacity duration-300 lg:hidden ${
          open ? 'opacity-100' : 'pointer-events-none opacity-0'
        }`}
        onClick={onClose}
      />

      <aside
        id="app-sidebar"
        className={`fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-slate-800 bg-slate-950/95 backdrop-blur-md transition-transform duration-300 ease-out lg:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center gap-3 px-5 py-5">
          <div className="grid h-10 w-10 place-items-center rounded-xl border border-emerald-400/30 bg-emerald-400/10 text-emerald-400 shadow-glow">
            <Flame className="h-5 w-5" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-bold tracking-[0.14em] text-slate-50">
              IGNIS<span className="font-medium text-emerald-400">360</span>
            </p>
            <p className="text-[10px] font-medium uppercase tracking-[0.16em] text-slate-500">
              Powered by <span className="text-slate-300">WILDTRACE AI</span>
            </p>
          </div>
          <button
            type="button"
            className="ml-auto grid h-9 w-9 place-items-center rounded-lg text-slate-400 transition hover:bg-slate-800 hover:text-slate-100 lg:hidden"
            onClick={onClose}
            aria-label="Close sidebar"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav aria-label="Main" className="flex-1 overflow-y-auto px-3 pb-4">
          {navigation.map((group) => (
            <div key={group.label} className="mb-5">
              <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-500">
                {group.label}
              </p>
              <ul className="space-y-1">
                {group.items.map(({ path, label, icon: Icon }) => (
                  <li key={path}>
                    <NavLink
                      to={path}
                      end={path === '/'}
                      onClick={onClose}
                      className={({ isActive }) =>
                        [
                          'group flex items-center gap-3 rounded-xl px-3 py-2 text-sm transition duration-200',
                          isActive
                            ? 'bg-emerald-400/10 text-emerald-300 shadow-[inset_2px_0_0_#10b981]'
                            : 'text-slate-400 hover:bg-slate-800/80 hover:text-slate-100',
                        ].join(' ')
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <Icon
                            className={`h-4 w-4 shrink-0 transition ${isActive ? 'text-emerald-400' : 'text-slate-500 group-hover:text-slate-200'}`}
                            aria-hidden="true"
                          />
                          <span className="truncate">{label}</span>
                        </>
                      )}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        <div className="border-t border-slate-800 p-4">
          <div className="flex items-center gap-3 rounded-xl border border-slate-800 bg-slate-900/70 px-3 py-3">
            <span className="relative flex h-2.5 w-2.5">
              <span className="absolute inline-flex h-full w-full animate-pulse-soft rounded-full bg-amber-400 opacity-70" />
              <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-amber-400" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-slate-200">Foundation mode</p>
              <p className="truncate text-[11px] text-slate-500">Live feeds not connected</p>
            </div>
            <Activity className="h-4 w-4 text-emerald-400" aria-hidden="true" />
          </div>
        </div>
      </aside>
    </>
  )
}
