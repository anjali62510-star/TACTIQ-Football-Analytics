import { useState } from 'react'
import { paths } from '../api/client'
import type { Competition, Page, Season } from '../api/client'
import { useResource } from '../api/useResource'
import { EntityMark } from '../components/EntityMark'
import { RequestState } from '../components/RequestState'
import { Badge, Button, PageHeader, Panel, SearchInput, SelectField, StateMessage } from '../components/ui'
import type { PlayerIdentity, PlayerTeam } from '../features/players/types'

const SIZE = 24
export function PlayerDirectory() {
  const [q, setQ] = useState('')
  const [team, setTeam] = useState('')
  const [competition, setCompetition] = useState('')
  const [season, setSeason] = useState('')
  const [offset, setOffset] = useState(0)
  const teams = useResource<Page<PlayerTeam>>(paths.playerTeams())
  const competitions = useResource<Page<Competition>>(paths.competitions())
  const seasons = useResource<Page<Season>>(competition ? paths.seasons(Number(competition)) : null)
  const result = useResource<Page<PlayerIdentity>>(paths.players({ q: q.trim() || undefined,
    team_id: team ? Number(team) : undefined, competition_id: competition ? Number(competition) : undefined,
    season_id: season ? Number(season) : undefined, limit: SIZE, offset }))
  const change = (set: (v: string) => void, value: string) => { set(value); setOffset(0) }
  return <>
    <PageHeader eyebrow="Analysis / Player archive" title="Player Profiles"
      description="Explore source-backed player identities and match performance." />
    <Panel className="player-directory">
      <div className="player-filters">
        <SearchInput label="Player name" value={q} onChange={v => change(setQ, v)} placeholder="Search players" />
        <SelectField label="Team" value={team} onChange={v => change(setTeam, v)} disabled={teams.status !== 'success'}
          options={[{ value: '', label: 'All teams' }, ...(teams.status === 'success' ? teams.data.items.map(t =>
            ({ value: String(t.team_id), label: t.name || 'Team ' + t.team_id })) : [])]} />
        <SelectField label="Competition" value={competition} onChange={v => { change(setCompetition, v); setSeason('') }}
          disabled={competitions.status !== 'success'} options={[{ value: '', label: 'All competitions' },
            ...(competitions.status === 'success' ? competitions.data.items.map(c =>
              ({ value: String(c.competition_id), label: c.name || 'Competition ' + c.competition_id })) : [])]} />
        <SelectField label="Season" value={season} onChange={v => change(setSeason, v)}
          disabled={!competition || seasons.status !== 'success'} options={[{ value: '', label: 'All seasons' },
            ...(seasons.status === 'success' ? seasons.data.items.map(s =>
              ({ value: String(s.season_id), label: s.name || 'Season ' + s.season_id })) : [])]} />
      </div>
      {[teams, competitions, ...(competition ? [seasons] : [])].map((r, i) => r.status === 'error' &&
        <RequestState key={i} status="error" message={r.message} retry={r.retry} />)}
      {result.status === 'loading' && <RequestState status="loading" retry={result.retry} />}
      {result.status === 'error' && <RequestState status="error" message={result.message} retry={result.retry} />}
      {result.status === 'success' && <>
        <div className="player-results-heading"><strong>{result.data.total} players</strong><span>Source roster identities</span></div>
        {!result.data.items.length ? <StateMessage kind="empty" title="No players found">Adjust the search or filters.</StateMessage> :
          <div className="player-grid">{result.data.items.map(p => <a className="player-card" key={p.player_id} href={'#player/' + p.player_id}>
            <div className="entity-card-top"><EntityMark name={p.name} kind="player" /><span className="player-id">ID {p.player_id}</span></div><strong>{p.name || 'Player ' + p.player_id}</strong>
            <span>{p.teams.map(t => t.name || 'Team ' + t.team_id).join(' · ') || 'Team unavailable'}</span>
            <div className="player-tags">{p.positions.length ? p.positions.map(pos => <Badge key={pos} tone="cyan">{pos}</Badge>) : <span>Position unavailable</span>}</div>
            <small>{p.listed_matches} listed matches</small>
          </a>)}</div>}
        <div className="player-pagination"><Button disabled={!offset} onClick={() => setOffset(Math.max(0, offset - SIZE))}>Previous</Button>
          <span>{result.data.total ? offset + 1 : 0}–{Math.min(offset + SIZE, result.data.total)} of {result.data.total}</span>
          <Button disabled={offset + SIZE >= result.data.total} onClick={() => setOffset(offset + SIZE)}>Next</Button></div>
      </>}
    </Panel>
  </>
}
