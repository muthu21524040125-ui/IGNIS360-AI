/**
 * Reusable empty / upcoming-phase panel.
 *
 * @param {{
 *   icon: import('react').ComponentType<{ className?: string, 'aria-hidden'?: boolean }>,
 *   eyebrow?: string,
 *   title: string,
 *   description: string,
 *   children?: import('react').ReactNode
 * }} props
 */
export function EmptyState({ icon: Icon, eyebrow = 'Coming later', title, description, children }) {
  return (
    <section className="animate-fade-in rounded-3xl border border-slate-800 bg-slate-900/60 p-8 shadow-glow md:p-12">
      <div className="mx-auto flex max-w-xl flex-col items-center text-center">
        <div className="mb-5 grid h-16 w-16 place-items-center rounded-2xl border border-emerald-400/20 bg-emerald-400/10 text-emerald-400">
          <Icon className="h-7 w-7" aria-hidden={true} />
        </div>
        <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-emerald-400">{eyebrow}</p>
        <h2 className="mt-3 text-2xl font-semibold tracking-tight text-slate-50">{title}</h2>
        <p className="mt-3 text-sm leading-6 text-slate-400">{description}</p>
        {children}
      </div>
    </section>
  )
}
