function Metric({ label, value }) {
  return (
    <div className="rounded-xl bg-slate-950 p-3">
      <p className="text-[10px] uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-lg font-semibold text-slate-200">{value ?? '—'}</p>
    </div>
  )
}

export function DataQualityPanel({ report }) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Data quality</h2>
          <p className="mt-1 text-[10px] text-slate-500">{report?.score_method || 'Computed from observed records and declared required fields.'}</p>
        </div>
        <span className="rounded-full border border-amber-400/20 bg-amber-400/5 px-2 py-1 text-[10px] text-amber-200">Quality score is not model confidence</span>
      </div>
      {report ? (
        <>
          <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
            <Metric label="Quality score" value={report.quality_score == null ? 'Not available' : `${report.quality_score}%`} />
            <Metric label="Records checked" value={report.record_count} />
            <Metric label="Missing values" value={report.missing_data_percent == null ? 'Not declared' : `${report.missing_data_percent}%`} />
            <Metric label="Conflicts" value={report.conflict_count} />
          </div>
          <div className="mt-3 flex flex-wrap gap-2 text-[10px] text-slate-400">
            <span>Duplicates {report.duplicate_count}</span>
            <span>· Invalid coordinates {report.invalid_coordinate_count}</span>
            <span>· Invalid timestamps {report.invalid_timestamp_count}</span>
            <span>· Outliers {report.outlier_count}</span>
            <span>· Sensor failures {report.sensor_failures?.length ?? 0}</span>
          </div>
          <p className="mt-3 text-[10px] text-slate-500">{report.note}</p>
        </>
      ) : <p className="mt-4 text-xs text-slate-500">A quality report is unavailable until dataset records are present.</p>}
    </section>
  )
}
