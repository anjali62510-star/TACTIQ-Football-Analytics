import { metricLabel, metricText } from './state'
import type { ScoutingReport, SpatialSummary } from './types'

export function Distribution({ title, counts, note }: { title:string; counts:Record<string,number>; note:string }) {
  const max = Math.max(0, ...Object.values(counts))
  return <div className="scout-chart"><h3>{title}</h3><p>{note}</p>
    {Object.keys(counts).length ? Object.entries(counts).map(([key,value]) => <div className="scout-bar-row" key={key}>
      <span>{key}</span><div className="scout-track" aria-hidden="true"><i style={{width:(max ? value/max*100 : 0)+'%'}} /></div>
      <strong>{value}</strong></div>) : <p>Unavailable for this selection.</p>}
  </div>
}
export function Fingerprints({ report }: { report:ScoutingReport }) {
  const specs = [['shots','Shot location distribution'],['channels','Passing channels'],
    ['progression','Progressive start zones'],['progression_identified','Identified progressive start zones']] as const
  const defense = Object.fromEntries(['tackles','interceptions','recoveries','clearances','blocks'].flatMap(k =>
    report.metrics[k]?.total == null ? [] : [[metricLabel(k),report.metrics[k].total!]]))
  const periods = report.fingerprint.period_shots as Record<string,number>|null
  return <div className="scout-chart-grid">
    {specs.map(([key,title]) => {
      const data = report.fingerprint[key] as SpatialSummary|undefined
      return <Distribution key={key} title={title} counts={data?.counts || {}}
        note={data ? `Mapped ${metricText(data.mapped,0)} / ${metricText(data.total,0)} · ${data.eligible_matches}/${data.selected_matches} eligible matches` : 'Coverage unavailable.'} />
    })}
    <Distribution title="Shots by period" counts={periods ? Object.fromEntries(Object.entries(periods).map(([k,v]) => ['Period '+k,v])) : {}}
      note="Recorded shots in playing periods, excluding shootouts." />
    <Distribution title="Defensive activity" counts={defense} note="Totals of recorded actions. Counts depend on opportunities." />
  </div>
}
export function MatchTrend({ report }: { report:ScoutingReport }) {
  const keys = ['shots','xg','tackles','interceptions'] as const
  return <div className="scout-chart-grid">{keys.map(key => {
    const max = Math.max(0,...report.matches.map(r => r.metrics[key] ?? 0))
    const v = report.variability[key]
    return <div className="scout-chart" key={key}><h3>{metricLabel(key)} by match</h3>
      <p>{v ? `Range ${metricText(v.min,2)}–${metricText(v.max,2)} · population SD ${metricText(v.population_sd,2)}` : 'Variability unavailable.'}</p>
      {report.matches.map(r => <div className="scout-bar-row" key={r.match_id}>
        <a href={'#match/'+r.match_id}>vs {r.opponent_name || r.opponent_id} · {r.date || r.match_id}</a>
        <div className="scout-track" aria-hidden="true"><i style={{width:(max && r.metrics[key] != null ? r.metrics[key]!/max*100 : 0)+'%'}} /></div>
        <strong>{metricText(r.metrics[key],2)}</strong></div>)}
    </div>
  })}</div>
}
