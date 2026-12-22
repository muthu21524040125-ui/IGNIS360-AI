import { EmptyState } from '../components/EmptyState'

/**
 * Generic upcoming-phase page used by workspaces that are routed but not built yet.
 *
 * @param {{
 *   title: string,
 *   phase: string,
 *   description: string,
 *   icon: import('react').ComponentType<{ className?: string, 'aria-hidden'?: boolean }>
 * }} props
 */
export default function PlaceholderPage({ title, phase, description, icon }) {
  return (
    <div className="mx-auto max-w-5xl animate-fade-in space-y-6">
      <header>
        <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-blue-400">Workspace</p>
        <h2 className="mt-2 text-3xl font-semibold text-white">{title}</h2>
      </header>
      <EmptyState icon={icon} eyebrow={phase} title={`${title} is not live yet`} description={description} />
    </div>
  )
}
