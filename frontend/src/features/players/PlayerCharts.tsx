import { useState } from 'react'
import type { PlayerMetrics, PlayerPerformance } from './types'
import { playerValue } from './types'

type Metric = keyof PlayerMetrics
function Bars({ title, metrics, entries }: { title: string; metrics: PlayerMetrics; entries: [Metric, string][] }) {
  const max = Math.max(0, ...entries.map(([key]) => metrics[key] ?? 0))
  return <div className="player-chart"><h3>{title}</h3>{entries.map(([key, label]) => {
    const value = metrics[key]
    return <div className="player-bar-row" key={key}><span>{label}</span>
      <div className="player-bar-track" aria-hidden="true"><i style={{ width: (value != null && max ? value / max * 100 : 0) + '%' }} /></div>
      <strong>{playerValue(value)}</strong></div>
  })}</div>
}

export function PlayerCharts({ metrics, rows }: { metrics: PlayerMetrics; rows: PlayerPerformance[] }) {
  const [trend, setTrend] = useState<'goals' | 'shots' | 'completed_passes' | 'tackles'>('shots')
  const chronological = [...rows].reverse()
  return <div className="player-chart-grid">
    <Bars title="Attacking contributions" metrics={metrics} entries={[['goals','Goals'],['assists','Assists'],['shots','Shots']]} />
    <Bars title="Passing volume" metrics={metrics} entries={[['passes_attempted','Attempts'],['completed_passes','Completed'],['key_passes','Key passes'],['progressive_passes','Progressive']]} />
    <Bars title="Defensive contributions" metrics={metrics} entries={[['tackles','Tackles'],['interceptions','Interceptions'],['recoveries','Recoveries'],['clearances','Clearances'],['blocks','Blocks']]} />
    <div className="player-chart"><h3>Match trend</h3>
      <label className="trend-select">Metric <select value={trend} onChange={e => setTrend(e.target.value as typeof trend)}>
        <option value="shots">Shots</option><option value="goals">Goals</option>
        <option value="completed_passes">Completed passes</option><option value="tackles">Tackles</option>
      </select></label>
      <p className="player-note">Recorded matches on this page</p>
      {chronological.map(row => <div className="trend-row" key={row.match_id}>
        <a href={'#match/' + row.match_id}>{row.date || 'Date unavailable'} · {row.opponent_name || 'Opponent unavailable'}</a>
        <strong>{playerValue(row.metrics[trend])}</strong>
        <div className="player-trend-track" aria-hidden="true"><i style={{ width: ((row.metrics[trend] ?? 0) / Math.max(1, ...rows.map(r => r.metrics[trend] ?? 0)) * 100) + '%' }} /></div></div>)}
      {!rows.length && <p>No recorded matches on this page.</p>}
    </div>
  </div>
}
