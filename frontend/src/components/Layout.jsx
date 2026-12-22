import { useMemo, useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Bell, Menu, Search } from 'lucide-react'
import { Sidebar } from './Sidebar'
import { allNavItems } from '../navigation'

/**
 * Application chrome: collapsible sidebar, top bar, and main content region.
 */
export function Layout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [searchOpen, setSearchOpen] = useState(false)
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const location = useLocation()
  const navigate = useNavigate()
  const current = allNavItems().find((item) => item.path === location.pathname)
  const searchResults = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    if (!query) return allNavItems().slice(0, 6)
    return allNavItems().filter((item) => item.label.toLowerCase().includes(query)).slice(0, 8)
  }, [searchQuery])

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-[60] focus:rounded-lg focus:bg-emerald-400 focus:px-3 focus:py-2 focus:text-slate-950"
      >
        Skip to content
      </a>

      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="lg:pl-72">
        <header className="relative sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-slate-800 bg-slate-950/85 px-4 backdrop-blur-md md:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              className="grid h-10 w-10 place-items-center rounded-xl border border-slate-800 text-slate-300 transition hover:border-slate-600 hover:text-white lg:hidden"
              aria-expanded={sidebarOpen}
              aria-controls="app-sidebar"
              aria-label="Open navigation"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-500">Workspace</p>
              <h1 className="truncate text-sm font-semibold text-slate-100">
                {current?.label || 'IGNIS 360 AI'}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="hidden items-center gap-2 rounded-full border border-slate-800 bg-slate-900 px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-400 sm:inline-flex">
              <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
              Virtual environment
            </span>
            <button
              type="button"
              className="grid h-10 w-10 place-items-center rounded-xl border border-slate-800 text-slate-400 transition hover:border-slate-600 hover:text-white"
              aria-label="Search workspace"
              aria-expanded={searchOpen}
              onClick={() => {
                setSearchOpen((open) => !open)
                setNotificationsOpen(false)
              }}
            >
              <Search className="h-4 w-4" />
            </button>
            <button
              type="button"
              className="grid h-10 w-10 place-items-center rounded-xl border border-slate-800 text-slate-400 transition hover:border-slate-600 hover:text-white"
              aria-label="Notifications"
              aria-expanded={notificationsOpen}
              onClick={() => {
                setNotificationsOpen((open) => !open)
                setSearchOpen(false)
              }}
            >
              <Bell className="h-4 w-4" />
            </button>
          </div>
          {searchOpen && (
            <div className="absolute right-16 top-14 z-50 w-[min(22rem,calc(100vw-2rem))] rounded-xl border border-slate-700 bg-slate-950 p-3 shadow-2xl">
              <label className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                Search workspaces
                <input
                  autoFocus
                  type="search"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm normal-case text-slate-100 outline-none focus:border-emerald-400"
                  placeholder="Type a workspace name"
                />
              </label>
              <div className="mt-2 max-h-64 overflow-auto">
                {searchResults.map((item) => (
                  <button
                    type="button"
                    key={item.path}
                    onClick={() => {
                      navigate(item.path)
                      setSearchOpen(false)
                      setSearchQuery('')
                    }}
                    className="block w-full rounded-lg px-3 py-2 text-left text-xs text-slate-300 hover:bg-slate-900"
                  >
                    {item.label}
                  </button>
                ))}
                {!searchResults.length && <p className="px-3 py-4 text-xs text-slate-500">No matching workspaces.</p>}
              </div>
            </div>
          )}
          {notificationsOpen && (
            <div className="absolute right-4 top-14 z-50 w-[min(22rem,calc(100vw-2rem))] rounded-xl border border-slate-700 bg-slate-950 p-4 shadow-2xl">
              <div className="flex items-center justify-between"><h2 className="text-sm font-semibold text-slate-100">Notifications</h2><span className="rounded-full bg-amber-400/10 px-2 py-1 text-[9px] text-amber-300">Virtual</span></div>
              <div className="mt-3 space-y-2 text-xs">
                <button type="button" onClick={() => { navigate('/simulation'); setNotificationsOpen(false) }} className="w-full rounded-lg border border-slate-800 p-3 text-left text-slate-300 hover:border-slate-600">
                  <span className="block text-[10px] text-emerald-400">Workspace ready</span>
                  Wildfire Simulation is connected to the local engine.
                </button>
                <div className="rounded-lg border border-slate-800 p-3 text-slate-500">No live sensor alerts. External feeds are not connected.</div>
              </div>
            </div>
          )}
        </header>

        <main id="main-content" className="min-h-[calc(100vh-4rem)] px-4 py-6 md:px-8 md:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
