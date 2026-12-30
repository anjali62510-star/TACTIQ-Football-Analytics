import { useState } from 'react'
import type { TeamAggregate, TeamMetrics, TeamTrend } from './types'
import { chartWidth, teamValue } from './types'

type Metric = keyof TeamMetrics
function Bar({ label, value, max, digits = 0, tone = 'cyan' }: {
  label: string; value: number | null; max: number; digits?: number; tone?: 'cyan' | 'amber' | 'violet'
}) {
  return <div className="team-bar-row"><span>{label}</span><div className="team-bar-track" aria-hidden="true">
    <i className={'team-bar-' + tone} style={{ width: chartWidth(value,max) + '%' }} /></div><strong>{teamValue(value,digits)}</strong></div>
}
function Counts({ title, metrics, entries }: { title: string; metrics: TeamMetrics; entries: [Metric,string][] }) {
  const max = Math.max(0, ...entries.map(([k]) => metrics[k] ?? 0))
  return <div className="team-chart"><h3>{title}</h3>{entries.map(([k,label]) =>
    <Bar key={k} label={label} value={metrics[k]} max={max} />)}</div>
}
function TrendPlot({ points, mode }: { points: TeamTrend[]; mode: 'goals' | 'xg' }) {
  const dated = points.filter(p => p.date).slice().sort((a,b) => a.date!.localeCompare(b.date!) || a.match_id-b.match_id)
  if (dated.length < 2) return null
  const series = mode === 'goals'
    ? [{ label:'Scored', key:'goals_scored' as const, color:'#126da8' }, { label:'Conceded', key:'goals_conceded' as const, color:'#a65b09' }]
    : [{ label:'xG', key:'xg' as const, color:'#6950a1' }]
  const values = dated.flatMap(p => series.map(s=>p[s.key])).filter((v): v is number => v != null && Number.isFinite(v))
  if (!values.length) return null
  const max = Math.max(1,...values)
  const x = (i:number) => 38 + i * 280 / (dated.length-1)
  const y = (v:number) => 112 - v * 90 / max
  return <figure className="team-trend-plot">
    <svg viewBox="0 0 340 146" role="img" aria-label={mode === 'goals' ? 'Goals scored and conceded by dated match, in chronological order' : 'Expected goals by dated match, in chronological order'}>
      {[0,.5,1].map(f=><g key={f}><line x1="38" x2="318" y1={y(max*f)} y2={y(max*f)} stroke="#dce5ef" />
        <text x="31" y={y(max*f)+4} textAnchor="end">{Number((max*f).toFixed(2))}</text></g>)}
      {series.map(s=><g key={s.key}>
        {dated.map((p,i)=>i > 0 && p[s.key] != null && dated[i-1][s.key] != null &&
          <line key={'line'+i} x1={x(i-1)} y1={y(dated[i-1][s.key]!)} x2={x(i)} y2={y(p[s.key]!)} stroke={s.color} strokeWidth="2.5" />)}
        {dated.map((p,i)=>p[s.key] != null && <circle key={p.match_id} cx={x(i)} cy={y(p[s.key]!)} r="3.5" fill={s.color}>
          <title>{p.date} · {s.label}: {p[s.key]}</title></circle>)}
      </g>)}
      <text x="38" y="135">{dated[0].date}</text><text x="318" y="135" textAnchor="end">{dated[dated.length-1].date}</text>
    </svg>
    <figcaption>{series.map(s=><span key={s.key}><i style={{background:s.color}} />{s.label}</span>)} · Dated match sequence</figcaption>
  </figure>
}

export function TeamCharts({ data }: { data: TeamAggregate }) {
  const [mode, setMode] = useState<'goals' | 'xg' | 'results'>('goals')
  const [side, setSide] = useState<'all' | 'home' | 'away'>('all')
  const points = data.trend.filter(p => side === 'all' || p.side === side)
  const max = Math.max(0, ...points.flatMap(p => mode === 'goals' ? [p.goals_scored ?? 0,p.goals_conceded ?? 0] : [p.xg ?? 0]))
  return <div className="team-chart-grid">
    <div className="team-chart team-trend"><h3>Match trends</h3>
      <div className="team-chart-controls"><label>Metric <select value={mode} onChange={e => setMode(e.target.value as typeof mode)}>
        <option value="goals">Goals</option><option value="xg">Expected goals</option><option value="results">Results</option></select></label>
        <label>Venue <select value={side} onChange={e => setSide(e.target.value as typeof side)}>
          <option value="all">All venues</option><option value="home">Home</option><option value="away">Away</option></select></label></div>
      <p className="team-note">{points.length} matches · {mode === 'goals' ? 'Goals per match · cyan scored, amber conceded' :
        mode === 'xg' ? 'Expected goals per match' : 'Recorded match outcome'}</p>
      {mode !== 'results' && <TrendPlot points={points} mode={mode} />}
      {points.map(p => <div className="team-trend-point" key={p.match_id}>
        <a href={'#match/' + p.match_id}>{p.date || 'Date unavailable'} · {p.side}</a>
        {mode === 'goals' ? <><Bar label="Scored" value={p.goals_scored} max={max} />
          <Bar label="Conceded" value={p.goals_conceded} max={max} tone="amber" /></> :
          mode === 'xg' ? <Bar label="xG" value={p.xg} max={max} digits={2} tone="violet" /> :
          <strong>{p.outcome || 'Unavailable'}</strong>}
      </div>)}
      {!points.length && <p>No matches in this scope.</p>}
    </div>
    <div className="team-chart"><h3>Home and away</h3>
      {(['home','away'] as const).map(s => { const r = data.by_side[s]; return <div className="team-side-row" key={s}>
        <strong>{s === 'home' ? 'Home' : 'Away'}</strong><span>{r ? r.matches + ' matches · ' +
          teamValue(r.wins) + ' W / ' + teamValue(r.draws) + ' D / ' + teamValue(r.losses) + ' L · ' +
          teamValue(r.metrics.goals_scored) + ' scored / ' + teamValue(r.metrics.goals_conceded) + ' conceded · ' +
          teamValue(r.metrics.xg,2) + ' xG' : 'No matches'}</span>
      </div> })}</div>
    <Counts title="Attacking volume" metrics={data.metrics} entries={[['shots','Shots'],['shots_on_target','On target'],
      ['shots_off_target','Off target'],['blocked_shots','Blocked']]} />
    <Counts title="Defensive actions" metrics={data.metrics} entries={[['tackles','Tackles'],['interceptions','Interceptions'],
      ['recoveries','Recoveries'],['clearances','Clearances'],['blocks','Blocks']]} />
  </div>
}
