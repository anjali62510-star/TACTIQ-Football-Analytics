import { PlayerLink } from '../players/PlayerLink'
import { useEffect, useState } from 'react'
import type { Match } from '../../api/client'
import { RequestState } from '../../components/RequestState'
import { Button, Panel, SectionHeader, SelectField, StateMessage } from '../../components/ui'
import { drawableEdges, originPoint } from './geometry'
import { NetworkPitch } from './NetworkPitch'
import type { PassingMetrics } from './types'
import { useNetwork } from './useNetwork'
import './passing-network.css'

function number(value: number | null | undefined, decimals = 0, suffix = '') {
  return value == null || !Number.isFinite(value) ? 'Unavailable' : value.toFixed(decimals) + suffix
}
const metrics: { key: keyof PassingMetrics; label: string; decimals?: number; suffix?: string }[] = [
  { key: 'attempts', label: 'Eligible passes' }, { key: 'completed', label: 'Completed' },
  { key: 'incomplete', label: 'Incomplete' }, { key: 'unknown', label: 'Unclassified' }, { key: 'completion_pct', label: 'Completion', decimals: 1, suffix: '%' },
  { key: 'progressive_passes', label: 'Progressive' },
]

export function PassingNetwork({ match }: { match: Match }) {
  const [team, setTeam] = useState<number | undefined>()
  const [player, setPlayer] = useState<number | undefined>()
  const [min, setMin] = useState(1)
  const result = useNetwork(match.match_id, { team, player, min })
  const [catalog, setCatalog] = useState<{ match: number; nodes: NonNullable<typeof result.data>['nodes'] } | null>(null)
  // Keep player options available while a filtered request is in flight.
  useEffect(() => {
    if (result.data && team === undefined) setCatalog({ match: match.match_id, nodes: result.data.nodes })
  }, [result.data, team, match.match_id])
  const nodes = result.data?.nodes ?? (catalog?.match === match.match_id ? catalog.nodes : [])
  const options = nodes.filter(n => team === undefined || n.team_id === team)
  const data = result.data
  const selected = data?.view.players.find(p => p.player_id === player)
  const selectPlayer = (id: number) => setPlayer(id)
  const clear = () => { setTeam(undefined); setPlayer(undefined); setMin(1) }
  const missing = data ? data.nodes.filter(n => !originPoint(n.average_pass_origin)).length : 0
  const drawn = data ? drawableEdges(data.nodes, data.edges.items).length : 0
  const home = match.home_team_name || 'Home team', away = match.away_team_name || 'Away team'
  return <Panel className="passing-network">
    <SectionHeader eyebrow="Passing intelligence" title="Interactive passing network"
      description="Directed completed passes between players, plotted at average pass origins." />
    <div className="network-controls">
      <fieldset><legend>Team</legend><div className="network-team-options">
        {([{ id: undefined, label: 'All teams' }, { id: match.home_team_id, label: home },
          { id: match.away_team_id, label: away }]).map(t =>
          <button key={t.label} type="button" aria-pressed={team === t.id}
            onClick={() => { setTeam(t.id); setPlayer(undefined) }}>{t.label}</button>)}
      </div></fieldset>
      <SelectField label="Minimum passes per link" value={String(min)} onChange={v => setMin(Number(v))}
        options={[1, 3, 5, 10, 20].map(n => ({ value: String(n), label: String(n) }))} />
      <SelectField label="Player" value={player === undefined ? '' : String(player)}
        onChange={v => setPlayer(v ? Number(v) : undefined)}
        options={[{ value: '', label: 'All players' }, ...options.map(n => ({
          value: String(n.player_id), label: (n.name || 'Player ' + n.player_id) + ' · ' + (n.team_id === match.home_team_id ? home : away),
        }))]} />
      <Button variant="ghost" onClick={clear}>Reset network</Button>
    </div>
    {result.error && <RequestState status="error" message={result.error} retry={result.retry} />}
    {!data && !result.error && <RequestState status="loading" retry={result.retry} />}
    {data && (!data.coverage_complete ? <StateMessage kind="empty" title="Passing coverage unavailable">
      Source pass coverage is incomplete.
    </StateMessage> : <>
      <div className="network-stat-grid" aria-label="Filtered passing statistics">
        {metrics.map(m => <div className="network-stat" key={m.key}><span>{m.label}</span>
          <strong>{number(data.view.metrics[m.key], m.decimals, m.suffix)}</strong></div>)}
      </div>
      <p className="network-scope">Statistics follow the selected team and player. Above one pass per link, only attempts
        with a qualifying directed pair are included. Completion uses classified attempts.</p>
      {data.edges.total ? <>
        <div className="pitch-frame"><NetworkPitch nodes={data.nodes} edges={data.edges.items} homeId={match.home_team_id}
          selected={player ?? null} onSelect={selectPlayer} highlighted={data.view.most_connected.slice(0, 3).map(p => p.player_id)} /></div>
        <div className="network-legend"><span><i className="home-dot" />{home}</span><span><i className="away-dot" />{away}</span>
          <span>Arrow = pass direction · Thickness = completed volume</span></div>
        {(missing > 0 || drawn < data.edges.total) && <p className="network-scope">{missing} players lack an origin.
          {' '}{data.edges.total - drawn} links lack sufficiently separated valid origins.</p>}
      </> : <StateMessage kind="empty" title="No passing links match these filters">
        Lower the minimum volume or reset the network.
      </StateMessage>}
      <div className="network-information">
        <div className="network-info-card"><h3>Player detail</h3>
          {selected ? <><strong><PlayerLink id={selected.player_id} name={selected.name} /></strong>
            <p>{selected.team_id === match.home_team_id ? home : away}</p>
            <dl>{[
              ['Passes made', number(selected.passing.attempts)], ['Completed sent', number(selected.passing.completed)],
              ['Completed received', number(selected.completed_received)], ['Incomplete', number(selected.passing.incomplete)],
              ['Completion', number(selected.passing.completion_pct, 1, '%')],
              ['Progressive', number(selected.passing.progressive_passes)],
            ].map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl></> :
            <p>Select a player node or use the player selector.</p>}
        </div>
        <div className="network-info-card"><h3>Most connected</h3>
          {data.view.most_connected.length ? <ol>{data.view.most_connected.map(p =>
            <li key={p.player_id}><button type="button" onClick={() => selectPlayer(p.player_id)}>
              {p.name || 'Player ' + p.player_id} <span>{number(p.visible_involvement)} completed passes involved</span>
            </button></li>)}</ol> : <p>No qualifying links.</p>}
        </div>
      </div>
      <p className="network-scope">Node locations are average completed-pass origins, not tracked player positions.
        Progressive counts are unavailable when classification is incomplete. {data.network_version}.</p>
      {data.warnings.map(w => <p className="coverage-warning" key={w}>{w}</p>)}
    </>)}
  </Panel>
}
