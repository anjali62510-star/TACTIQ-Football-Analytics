import { useState } from 'react'
import { paths } from '../api/client'
import type { Competition, Match, Page, Season } from '../api/client'
import { useResource } from '../api/useResource'
import { RequestState } from '../components/RequestState'
import { Icon } from '../components/Icon'
import { Badge, Button, PageHeader, Panel, SelectField, StateMessage } from '../components/ui'

export function matchDate(date: string | null) {
  if (!date) return 'Date unavailable'
  const parsed = new Date(date + 'T12:00:00Z')
  return Number.isNaN(parsed.valueOf()) ? 'Date unavailable' :
    new Intl.DateTimeFormat('en', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(parsed)
}
export function teamName(name: string | null, id: number) { return name || 'Team ' + id }
export function score(value: number | null) { return value === null ? '—' : String(value) }

export function MatchExplorer({ selected }: { selected: number | null }) {
  const [competition, setCompetition] = useState('')
  const [season, setSeason] = useState('')
  const [offset, setOffset] = useState(0)
  const competitions = useResource<Page<Competition>>(paths.competitions())
  const seasons = useResource<Page<Season>>(competition ? paths.seasons(Number(competition)) : null)
  const matches = useResource<Page<Match>>(paths.matches({
    competition_id: competition ? Number(competition) : undefined,
    season_id: season ? Number(season) : undefined, limit: 12, offset,
  }))
  return <>
    <PageHeader eyebrow="Match workspace / 01" title="Match Explorer"
      description="Explore the available match archive and open a match for its source-backed performance metrics." />
    <Panel className="explorer-panel">
      <div className="explorer-toolbar">
        <div><div className="eyebrow">Match archive</div><h2>Available matches</h2></div>
        {matches.status === 'success' && <Badge tone="cyan">{matches.data.total} matches</Badge>}
      </div>
      {competitions.status === 'error' && <RequestState status="error" message={competitions.message} retry={competitions.retry} />}
      <div className="field-grid explorer-filters">
        <SelectField label="Competition" value={competition} onChange={value => { setCompetition(value); setSeason(''); setOffset(0) }}
          options={[{ value: '', label: 'All competitions' }, ...(competitions.status === 'success' ?
            competitions.data.items.map(c => ({ value: String(c.competition_id), label: c.name || 'Competition ' + c.competition_id })) : [])]} />
        <SelectField label="Season" value={season} onChange={value => { setSeason(value); setOffset(0) }}
          options={[{ value: '', label: 'All seasons' }, ...(competition && seasons.status === 'success' ?
            seasons.data.items.map(s => ({ value: String(s.season_id), label: s.name || 'Season ' + s.season_id })) : [])]} />
      </div>
      {competition && seasons.status === 'error' && <RequestState status="error" message={seasons.message} retry={seasons.retry} />}
      {matches.status === 'loading' && <RequestState status="loading" retry={matches.retry} />}
      {matches.status === 'error' && <RequestState status="error" message={matches.message} retry={matches.retry} />}
      {matches.status === 'success' && (matches.data.items.length === 0 ?
        <StateMessage kind="empty" title="No matches found">Try another filter or import a match into the local database.</StateMessage> :
        <div className="match-list">{matches.data.items.map(m => <a key={m.match_id} href={'#match/' + m.match_id}
          className={'match-row' + (selected === m.match_id ? ' match-row--selected' : '')}>
          <div className="match-context"><span>{m.competition_name || 'Competition ' + m.competition_id} · {m.season_name || 'Season ' + m.season_id}</span>
            <span>{matchDate(m.date)}</span></div>
          <div className="match-pair"><strong>{teamName(m.home_team_name, m.home_team_id)}</strong>
            <span className="score-chip">{score(m.home_score)} <span>:</span> {score(m.away_score)}</span>
            <strong>{teamName(m.away_team_name, m.away_team_id)}</strong></div>
          <Icon name="chevron" />
        </a>)}</div>)}
      {matches.status === 'success' && matches.data.total > matches.data.limit && <div className="pagination">
        <Button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 12))}>Previous</Button>
        <span>{offset + 1}–{Math.min(offset + 12, matches.data.total)} of {matches.data.total}</span>
        <Button disabled={offset + 12 >= matches.data.total} onClick={() => setOffset(offset + 12)}>Next</Button>
      </div>}
    </Panel>
  </>
}
