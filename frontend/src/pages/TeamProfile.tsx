import { queryPath } from '../api/client'
import { readWorkspace, profileHash, teamWorkflow, scopedHash } from '../features/workspace/state'
import { useState } from 'react'
import { paths } from '../api/client'
import type { Competition, Page, Season } from '../api/client'
import { refreshResources, useResource } from '../api/useResource'
import { DataFreshness } from '../components/DataFreshness'
import { RequestState } from '../components/RequestState'
import { Button, DataTable, PageHeader, Panel, SectionHeader, SelectField, StateMessage } from '../components/ui'
import { TeamCharts } from '../features/teams/TeamCharts'
import { TeamLink } from '../features/teams/TeamLink'
import { teamScore, teamValue } from '../features/teams/types'
import type { TeamAggregate, TeamIdentity, TeamMetrics, TeamPerformance } from '../features/teams/types'

const groups: { title: string; fields: [keyof TeamMetrics,string,number?,string?][] }[] = [
  { title:'Attacking', fields:[['shots','Shots'],['shots_on_target','On target'],['shots_off_target','Off target'],
    ['blocked_shots','Blocked'],['xg','Expected goals',2],['non_penalty_xg','Non-penalty xG',2],
    ['goals_minus_xg','Shot goals minus xG',2],['conversion_pct','Shot conversion',1,'%']] },
  { title:'Passing', fields:[['passes_attempted','Attempts'],['completed_passes','Completed'],['incomplete_passes','Incomplete'],
    ['unclassified_passes','Unclassified'],['pass_completion_pct','Completion',1,'%'],['key_passes','Key passes'],
    ['progressive_passes','Progressive passes'],['progressive_evaluable','Progression evaluable'],['progressive_unknown','Progression unknown']] },
  { title:'Defensive', fields:[['tackles','Tackles'],['interceptions','Interceptions'],['recoveries','Recoveries'],
    ['clearances','Clearances'],['blocks','Blocks']] },
  { title:'Discipline', fields:[['fouls_committed','Fouls'],['yellow_cards','Yellow cards'],['red_cards','Red cards']] },
]
const SIZE = 10

export function TeamProfile({ id }: { id: number }) {
  const workspace=readWorkspace(window.location.hash)
  const competition=workspace.competition?String(workspace.competition):''
  const season=workspace.season?String(workspace.season):''
  const [side,setSide] = useState('')
  const [outcome,setOutcome] = useState('')
  const [sort,setSort] = useState('newest')
  const [offset,setOffset] = useState(0)
  const [rosterOffset,setRosterOffset]=useState(0)
  const scope = { competition_id: competition ? Number(competition) : undefined, season_id: season ? Number(season) : undefined }
  const identity = useResource<TeamIdentity>(paths.team(id))
  const competitions = useResource<Page<Competition>>(paths.competitions())
  const seasons = useResource<Page<Season>>(competition ? paths.seasons(Number(competition)) : null)
  const stats = useResource<TeamAggregate>(identity.status === 'success' ? paths.teamMetrics(id,scope) : null)
  const history = useResource<Page<TeamPerformance>>(identity.status === 'success' ?
    paths.teamMatches(id,{ ...scope, side:side || undefined, outcome:outcome || undefined, sort, limit:SIZE, offset }) : null)
  const roster=useResource<Page<{player_id:number;name:string|null}>>(identity.status==='success' ?
    queryPath('/players',{team_id:id,competition_id:workspace.competition || undefined,season_id:workspace.season || undefined,limit:20,offset:rosterOffset}) : null)
  return <>
    <a className="back-link" href="#teams">← Team directory</a>
    {identity.status === 'loading' && <Panel><RequestState status="loading" retry={identity.retry} /></Panel>}
    {identity.status === 'error' && <Panel><RequestState status="error" message={identity.message} retry={identity.retry} /></Panel>}
    {identity.status === 'success' && <div className="team-profile">
      <PageHeader identity="team" eyebrow={'Team profile / ' + id} title={identity.data.name || 'Team ' + id}
        description="Recorded match results and event-derived performance." />
      <DataFreshness status={stats.status} fetchedAt={stats.fetchedAt}
        onRefresh={()=>refreshResources([stats.resourcePath,history.resourcePath,roster.resourcePath])} />
      <nav className="reference-links" aria-label="Team workflows">
        <a href={teamWorkflow('scouting',id,workspace)}>Team scouting</a>
        <a href={teamWorkflow('opposition',id,workspace)}>Opposition analysis</a>
      </nav>
      <Panel><div className="team-filters">
        <SelectField label="Competition" value={competition} disabled={competitions.status !== 'success'}
          onChange={v => { window.location.hash=profileHash('team',id,{competition:v?Number(v):null,season:null}) }}
          options={[{ value:'',label:'All competitions' }, ...(competitions.status === 'success' ? competitions.data.items.map(c =>
            ({ value:String(c.competition_id),label:c.name || 'Competition ' + c.competition_id })) : [])]} />
        <SelectField label="Season" value={season} disabled={!competition || seasons.status !== 'success'}
          onChange={v => { window.location.hash=profileHash('team',id,{competition:workspace.competition,season:v?Number(v):null}) }} options={[{ value:'',label:'All seasons' },
            ...(seasons.status === 'success' ? seasons.data.items.map(s => ({ value:String(s.season_id),label:s.name || 'Season ' + s.season_id })) : [])]} />
      </div>
      {[competitions, ...(competition ? [seasons] : [])].map((r,i) => r.status === 'error' &&
        <RequestState key={i} status="error" message={r.message} retry={r.retry} />)}</Panel>
      {stats.status === 'loading' && <Panel><RequestState status="loading" retry={stats.retry} /></Panel>}
      {stats.status === 'error' && <Panel><RequestState status="error" message={stats.message} retry={stats.retry} /></Panel>}
      {stats.status === 'success' && <>
        <Panel><SectionHeader eyebrow="Recorded results" title="Match record" description="Totals for the selected competition and season scope." />
          <div className="team-record-summary">
            <div className="record-total"><span>Matches</span><strong>{teamValue(stats.data.matches)}</strong></div>
            <dl className="record-outcomes">
              {([['Wins',stats.data.wins],['Draws',stats.data.draws],['Losses',stats.data.losses]] as [string,number|null][])
                .map(([label,value])=><div key={label}><dt>{label}</dt><dd>{teamValue(value)}</dd></div>)}
            </dl>
          </div>
          <dl className="record-detail">
            {([['Goals scored',stats.data.metrics.goals_scored],['Goals conceded',stats.data.metrics.goals_conceded],
              ['Goal difference',stats.data.metrics.goal_difference],['Home matches',stats.data.home_matches],
              ['Away matches',stats.data.away_matches]] as [string,number|null][])
              .map(([label,value])=><div key={label}><dt>{label}</dt><dd>{teamValue(value)}</dd></div>)}
          </dl>
          <p className="team-note">Results use the stored match score. Shootout winners are not inferred.</p>
          {stats.data.source_coverage && <p className="coverage-warning">{stats.data.source_coverage.reconciled_matches} / {stats.data.source_coverage.selected_matches} parsed sources reconciled. Upstream completeness unknown; missing metrics remain unavailable.</p>}
        </Panel>
        <div className="team-metric-grid">{groups.map(g => <Panel key={g.title}><SectionHeader title={g.title} />
          <dl className="team-metric-list">{g.fields.map(([k,label,d,s]) => <div key={k}><dt>{label}</dt><dd>{teamValue(stats.data.metrics[k],d,s)}
            {stats.data.metric_eligible_matches?.[k] != null && stats.data.metric_eligible_matches[k] < stats.data.matches &&
              <small> · {stats.data.metric_eligible_matches[k]} / {stats.data.matches} eligible</small>}</dd></div>)}</dl>
          {g.title === 'Attacking' && <p className="team-note">xG coverage {teamValue(stats.data.metrics.shots_with_xg)} / {teamValue(stats.data.metrics.shots)} shots.
            Incomplete xG makes the total unavailable. Shot conversion excludes own goals.</p>}
          {g.title === 'Passing' && <p className="team-note">Progression is shown only when all eligible passes can be classified. Completion uses classified passes.</p>}
        </Panel>)}</div>
        <Panel><SectionHeader eyebrow="Visual analysis" title="Team performance" description="Source totals and per-match trends for the selected scope." />
          <TeamCharts data={stats.data} />
          <p className="team-note">Each chart uses its own scale. Missing values remain unavailable. Metric version {stats.data.metric_version}.</p>
          {stats.data.warnings.map(w => <p className="coverage-warning" key={w}>{w}</p>)}
        </Panel>
      </>}
      <Panel><SectionHeader eyebrow="Source matches" title="Match history" />
        <div className="team-filters">
          <SelectField label="Venue" value={side} onChange={v => { setSide(v); setOffset(0) }}
            options={[{value:'',label:'All venues'},{value:'home',label:'Home'},{value:'away',label:'Away'}]} />
          <SelectField label="Result" value={outcome} onChange={v => { setOutcome(v); setOffset(0) }}
            options={[{value:'',label:'All results'},{value:'win',label:'Win'},{value:'draw',label:'Draw'},{value:'loss',label:'Loss'}]} />
          <SelectField label="Sort" value={sort} onChange={v => { setSort(v); setOffset(0) }}
            options={[{value:'newest',label:'Newest first'},{value:'oldest',label:'Oldest first'}]} />
        </div>
        {history.status === 'loading' && <RequestState status="loading" retry={history.retry} />}
        {history.status === 'error' && <RequestState status="error" message={history.message} retry={history.retry} />}
        {history.status === 'success' && <>
          {history.data.items.length ? <DataTable caption="Team match history" headings={['Date','Competition','Opponent','Venue','Score','Result','xG']}
            rows={history.data.items.map(r => [<a href={scopedHash('match/'+r.match_id,workspace)}>{r.date || 'Date unavailable'}</a>,
              r.competition_name || 'Unavailable', <TeamLink id={r.opponent_id} name={r.opponent_name} />, r.side,
              teamScore(r), r.outcome || 'Unavailable', teamValue(r.metrics.xg,2)])} /> :
            <StateMessage kind="empty" title="No matching matches">Adjust the history filters.</StateMessage>}
          <div className="team-pagination"><Button disabled={!offset} onClick={() => setOffset(Math.max(0,offset-SIZE))}>Previous</Button>
            <span>{history.data.total ? offset+1 : 0}–{Math.min(offset+SIZE,history.data.total)} of {history.data.total}</span>
            <Button disabled={offset+SIZE >= history.data.total} onClick={() => setOffset(offset+SIZE)}>Next</Button></div>
        </>}
      </Panel>
      <Panel className="team-roster"><SectionHeader title="Listed players" description="Players listed for this team in the selected scope." />
        {roster.status==='loading' && <RequestState status="loading" retry={roster.retry} />}
        {roster.status==='error' && <RequestState status="error" message={roster.message} retry={roster.retry} />}
        {roster.status==='success' && <>
          {!roster.data.items.length?<StateMessage kind="empty" title="No listed players">Change the scope to view players.</StateMessage>:
            <div className="workspace-cards">{roster.data.items.map(p=><a key={p.player_id} href={profileHash('player',p.player_id,workspace,id)}>
              {p.name || 'Player '+p.player_id}</a>)}</div>}
          <div className="team-pagination"><Button disabled={!rosterOffset} onClick={()=>setRosterOffset(Math.max(0,rosterOffset-20))}>Previous players</Button>
            <span>{roster.data.total} listed players</span><Button disabled={rosterOffset+20>=roster.data.total}
              onClick={()=>setRosterOffset(rosterOffset+20)}>Next players</Button></div>
        </>}
      </Panel>
    </div>}
  </>
}
