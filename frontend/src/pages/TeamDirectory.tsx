import { useState } from 'react'
import { paths } from '../api/client'
import type { Competition, Page, Season } from '../api/client'
import { useResource } from '../api/useResource'
import { EntityMark } from '../components/EntityMark'
import { RequestState } from '../components/RequestState'
import { Button, PageHeader, Panel, SearchInput, SelectField, StateMessage } from '../components/ui'
import type { TeamDirectoryItem } from '../features/teams/types'

const SIZE = 24
export function TeamDirectory() {
  const [q, setQ] = useState('')
  const [competition, setCompetition] = useState('')
  const [season, setSeason] = useState('')
  const [offset, setOffset] = useState(0)
  const competitions = useResource<Page<Competition>>(paths.competitions())
  const seasons = useResource<Page<Season>>(competition ? paths.seasons(Number(competition)) : null)
  const teams = useResource<Page<TeamDirectoryItem>>(paths.teams({ q: q.trim() || undefined,
    competition_id: competition ? Number(competition) : undefined, season_id: season ? Number(season) : undefined,
    limit: SIZE, offset }))
  return <>
    <PageHeader eyebrow="Analysis / Team archive" title="Team Profiles" description="Explore source-backed team records and performance." />
    <Panel>
      <div className="team-filters">
        <SearchInput label="Team name" value={q} onChange={v => { setQ(v); setOffset(0) }} placeholder="Search teams" />
        <SelectField label="Competition" value={competition} disabled={competitions.status !== 'success'}
          onChange={v => { setCompetition(v); setSeason(''); setOffset(0) }}
          options={[{ value:'',label:'All competitions' }, ...(competitions.status === 'success' ? competitions.data.items.map(c =>
            ({ value:String(c.competition_id),label:c.name || 'Competition ' + c.competition_id })) : [])]} />
        <SelectField label="Season" value={season} disabled={!competition || seasons.status !== 'success'}
          onChange={v => { setSeason(v); setOffset(0) }} options={[{ value:'',label:'All seasons' },
            ...(seasons.status === 'success' ? seasons.data.items.map(s => ({ value:String(s.season_id),label:s.name || 'Season ' + s.season_id })) : [])]} />
      </div>
      {[competitions, ...(competition ? [seasons] : [])].map((r,i) => r.status === 'error' &&
        <RequestState key={i} status="error" message={r.message} retry={r.retry} />)}
      {teams.status === 'loading' && <RequestState status="loading" retry={teams.retry} />}
      {teams.status === 'error' && <RequestState status="error" message={teams.message} retry={teams.retry} />}
      {teams.status === 'success' && <>
        <div className="team-results"><strong>{teams.data.total} teams</strong><span>Recorded match archive</span></div>
        {teams.data.items.length ? <div className="team-grid">{teams.data.items.map(t =>
          <a className="team-card" key={t.team_id} href={'#team/' + t.team_id}>
            <div className="entity-card-top"><EntityMark name={t.name} kind="team" /><small>TEAM / {t.team_id}</small></div><strong>{t.name || 'Team ' + t.team_id}</strong>
            <span>{t.matches} recorded {t.matches === 1 ? 'match' : 'matches'}</span>
          </a>)}</div> : <StateMessage kind="empty" title="No teams found">Adjust the search or filters.</StateMessage>}
        <div className="team-pagination"><Button disabled={!offset} onClick={() => setOffset(Math.max(0,offset-SIZE))}>Previous</Button>
          <span>{teams.data.total ? offset+1 : 0}–{Math.min(offset+SIZE,teams.data.total)} of {teams.data.total}</span>
          <Button disabled={offset+SIZE >= teams.data.total} onClick={() => setOffset(offset+SIZE)}>Next</Button></div>
      </>}
    </Panel>
  </>
}
