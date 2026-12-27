import { useState } from 'react'
import type { TeamAggregate, TeamMetrics } from './types'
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
