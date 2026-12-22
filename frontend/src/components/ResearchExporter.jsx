function download(filename, contents, type) {
  const url = URL.createObjectURL(new Blob([contents], { type }))
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

/**
 * Export metadata and a conservative research summary.
 */
export function ResearchExporter({ unknownSpecies = [], calls = [], summary = {} }) {
  const exportJson = () => download(
    'ignis-discovery-data.json',
    JSON.stringify({ unknownSpecies, calls, summary }, null, 2),
    'application/json',
  )
  const exportCsv = () => {
    const header = 'temporary_name,observations_count,confidence,synthetic,proposed_taxon'
    const rows = unknownSpecies.map((item) =>
      [item.temporary_name, item.observations_count, item.confidence, item.is_synthetic, item.proposed_taxon || '']
        .map((value) => `"${String(value).replaceAll('"', '""')}"`)
        .join(','),
    )
    download('ignis-unknown-clusters.csv', [header, ...rows].join('\n'), 'text/csv')
  }
  const exportReport = () => {
    const report = [
      'IGNIS 360 AI — Discovery review summary',
      `Temporary novelty clusters: ${summary.temporary_unknown_clusters || 0}`,
      `Behavior review flags: ${summary.behavior_review_flags || 0}`,
      `Acoustic feature clusters: ${summary.novel_acoustic_clusters || 0}`,
      '',
      'No taxonomic identification or distress diagnosis is confirmed by unsupervised scores.',
      'Synthetic examples are excluded from scientific findings.',
    ].join('\n')
    download('ignis-discovery-research-summary.txt', report, 'text/plain')
  }

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-slate-100">Research export</h2>
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" onClick={exportJson} className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300">Export JSON</button>
        <button type="button" onClick={exportCsv} className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300">Export CSV</button>
        <button type="button" onClick={exportReport} className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300">Generate summary</button>
      </div>
      <p className="mt-3 text-[10px] leading-relaxed text-slate-500">Audio bytes are not retained, so WAV export is unavailable. Citation metadata is not generated without dataset provenance.</p>
    </section>
  )
}
