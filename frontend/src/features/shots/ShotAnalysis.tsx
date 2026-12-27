import { PlayerLink } from '../players/PlayerLink'
import { useState } from 'react'
import { paths } from '../../api/client'
import type { Match } from '../../api/client'
import { useResource } from '../../api/useResource'
import { RequestState } from '../../components/RequestState'
import { Badge, Panel, SectionHeader, StateMessage } from '../../components/ui'
import { categoryLabels, formatShotMetric, periodClock, shotPosition } from './geometry'
import { ShotPitch, ShotShape } from './ShotPitch'
import type { ShotCategory, ShotMetrics, ShotResponse, ShotSide } from './types'
import './shot-analysis.css'

const categories: ShotCategory[] = ['goal', 'saved', 'blocked', 'off_target', 'unclassified']
const metricLabels: { key: keyof ShotMetrics; label: string; decimals?: number }[] = [
  { key: 'shots', label: 'Eligible shots' }, { key: 'goals', label: 'Goals' },
  { key: 'shots_on_target', label: 'On target' }, { key: 'blocked_shots', label: 'Blocked' },
  { key: 'shots_off_target', label: 'Off target' }, { key: 'xg', label: 'Total xG', decimals: 2 },
  { key: 'average_xg_per_shot', label: 'xG / shot', decimals: 2 },
]

export function ShotAnalysis({ match }: { match: Match }) {
  const [side, setSide] = useState<ShotSide | ''>('')
  const [category, setCategory] = useState<ShotCategory | ''>('')
  const [selected, setSelected] = useState<string | null>(null)
  const params = new URLSearchParams()
  if (side) params.set('side', side)
  if (category) params.set('category', category)
  const query = params.toString()
  const response = useResource<ShotResponse>(paths.shots(match.match_id) + (query ? '?' + query : ''))
  const data = response.status === 'success' ? response.data : null
  const records = data?.map.records.filter(r => (!side || r.side === side) && (!category || r.category === category)) ?? []
  const detail = records.find(r => r.event_id === selected)
  const missingLocations = records.filter(r => !shotPosition(r.location)).length
  const changeSide = (next: ShotSide | '') => { setSide(next); setSelected(null) }
  const changeCategory = (next: ShotCategory | '') => { setCategory(next); setSelected(null) }
  const home = match.home_team_name || 'Home team'
  const away = match.away_team_name || 'Away team'
  return <Panel className="shot-analysis">
    <SectionHeader eyebrow="Shot intelligence" title="Interactive shot map"
      description="Explore recorded attempts. Both teams attack toward the right goal." />
    <div className="shot-filters">
      <fieldset><legend>Team</legend><div className="shot-filter-options">
        {([['', 'All shots'], ['home', home], ['away', away]] as const).map(([id, label]) =>
          <button key={id} type="button" aria-pressed={side === id} onClick={() => changeSide(id)}>{label}</button>)}
      </div></fieldset>
      <fieldset><legend>Outcome</legend><div className="shot-filter-options">
        <button type="button" aria-pressed={!category} onClick={() => changeCategory('')}>All outcomes</button>
        {categories.filter(c => c !== 'unclassified' || data?.map.records.some(r => r.category === c)).map(c =>
          <button key={c} type="button" aria-pressed={category === c} onClick={() => changeCategory(c)}>{categoryLabels[c]}</button>)}
      </div></fieldset>
    </div>
    {response.status === 'loading' && <RequestState status="loading" retry={response.retry} />}
    {response.status === 'error' && <RequestState status="error" message={response.message} retry={response.retry} />}
    {data && (!data.map.coverage_complete ? <StateMessage kind="empty" title="Shot coverage unavailable">
      The source does not provide complete shot coverage.
    </StateMessage> : <>
      <div className="shot-stat-grid" aria-label="Filtered shot statistics">
        {metricLabels.map(m => <div className="shot-stat" key={m.key}><span>{m.label}</span>
          <strong>{formatShotMetric(data.selection.metrics[m.key], m.decimals)}</strong></div>)}
      </div>
      {data.selection.metrics.xg == null && records.length > 0 && <p className="coverage-warning">
        xG totals and averages are unavailable because at least one selected shot lacks xG.</p>}
      {records.length === 0 ? <StateMessage kind="empty" title="No shots match these filters">
        Choose another team or outcome to explore the map.
      </StateMessage> : <>
        <div className="pitch-frame"><ShotPitch records={records} selected={detail?.event_id ?? null} onSelect={setSelected} /></div>
        <div className="shot-legend" aria-label="Shot outcome legend">
          {categories.filter(c => c !== 'unclassified' || records.some(r => r.category === c)).map(c =>
            <span key={c}><svg viewBox="-5 -5 10 10" className={`shot-marker shot-marker--${c}`} aria-hidden="true">
              <g className="shot-shape"><ShotShape category={c} radius={2.5} /></g></svg>{categoryLabels[c]}</span>)}
          <span>Marker size reflects xG · hollow means unavailable</span>
        </div>
        {missingLocations > 0 && <p className="coverage-warning">{missingLocations} selected shots lack valid coordinates and are omitted from the pitch.</p>}
        <div className="shot-detail">
          <div><label htmlFor="shot-detail-select">Inspect a shot</label>
            <select id="shot-detail-select" value={detail?.event_id ?? ''} onChange={e => setSelected(e.target.value || null)}>
              <option value="">Choose a shot</option>
              {records.map(r => <option key={r.event_id} value={r.event_id}>
                {r.player_name || 'Unknown player'} · {r.team_name || r.team_id} · P{r.period} · {categoryLabels[r.category]}
              </option>)}
            </select>
          </div>
          {detail ? <div aria-live="polite"><h3><PlayerLink id={detail.player_id} name={detail.player_name} /></h3>
            <dl className="shot-detail-list">
              <div><dt>Team</dt><dd>{detail.team_name || 'Unavailable'}</dd></div>
              <div><dt>Period / minute</dt><dd>{detail.period} / {periodClock(detail.timestamp) ?? 'Unavailable'} (period clock)</dd></div>
              <div><dt>Outcome</dt><dd>{detail.outcome?.name || 'Unavailable'}</dd></div>
              <div><dt>xG</dt><dd>{formatShotMetric(detail.xg, 3)}</dd></div>
              <div><dt>Shot type</dt><dd>{detail.shot_type || 'Unavailable'}</dd></div>
              <div><dt>Body part</dt><dd>{detail.body_part || 'Unavailable'}</dd></div>
              {!shotPosition(detail.location) && <div><dt>Location</dt><dd>Unavailable</dd></div>}
            </dl></div> : <p className="muted">Focus, hover or select a marker, or choose a shot from the list.</p>}
        </div>
      </>}
      <div className="shot-team-comparison"><h3>Team comparison</h3>
        <div>{data.selection.teams.filter(t => !side || t.team_id === (side === 'home' ? match.home_team_id : match.away_team_id)).map(t =>
          <div className="shot-team-card" key={t.team_id}><strong>{t.team_name || 'Team ' + t.team_id}</strong>
            <span>{formatShotMetric(t.metrics.shots)} shots</span><span>{formatShotMetric(t.metrics.xg, 2)} xG</span>
          </div>)}</div>
      </div>
      <div className="method-note"><div><Badge tone="cyan">Source metrics</Badge>
        <p>StatsBomb event locations use a 120 × 80 pitch. Shootouts and own goals are excluded. xG is supplied by StatsBomb.</p>
        <p>Metric version {data.analytics.metric_version}. {data.analytics.warnings.join(' ')}</p></div></div>
    </>)}
  </Panel>
}
