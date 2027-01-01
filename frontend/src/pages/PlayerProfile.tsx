import { queryPath } from '../api/client'
import { readWorkspace, playerWorkflow, positiveId, profileHash, scopedHash } from '../features/workspace/state'
import { useState } from 'react'
import { paths } from '../api/client'
import type { Page } from '../api/client'
import { refreshResources, useResource } from '../api/useResource'
import { DataFreshness } from '../components/DataFreshness'
import { RequestState } from '../components/RequestState'
import { Badge, Button, DataTable, PageHeader, Panel, SectionHeader, StateMessage } from '../components/ui'
import { PlayerCharts } from '../features/players/PlayerCharts'
import { appearance, playerValue, playingTime } from '../features/players/types'
import type { PlayerAggregate, PlayerIdentity, PlayerMetrics, PlayerPerformance } from '../features/players/types'

const groups: { title: string; fields: [keyof PlayerMetrics, string, number?, string?][] }[] = [
  { title: 'Attacking', fields: [['goals','Goals'],['assists','Assists'],['shots','Shots'],['xg','Expected goals',2],['non_penalty_xg','Non-penalty xG',2]] },
  { title: 'Passing', fields: [['passes_attempted','Pass attempts'],['completed_passes','Completed passes'],['pass_completion_pct','Completion',1,'%'],['key_passes','Key passes'],['progressive_passes','Progressive passes']] },
  { title: 'Defensive', fields: [['tackles','Tackles'],['interceptions','Interceptions'],['recoveries','Recoveries'],['clearances','Clearances'],['blocks','Blocks']] },
  { title: 'Discipline', fields: [['fouls_committed','Fouls committed'],['yellow_cards','Yellow cards'],['red_cards','Red cards']] },
]
const SIZE = 10

export function PlayerProfile({ id }: { id: number }) {
  const [offset, setOffset] = useState(0)
  const scope=readWorkspace(window.location.hash)
  const team=positiveId(new URLSearchParams(window.location.hash.split('?')[1] || '').get('team'))
  const filters={team_id:team || undefined,competition_id:scope.competition || undefined,season_id:scope.season || undefined}
  const identity = useResource<PlayerIdentity>(paths.player(id))
  const stats = useResource<PlayerAggregate>(identity.status === 'success' ? queryPath(paths.playerMetrics(id),filters) : null)
  const history = useResource<Page<PlayerPerformance>>(identity.status === 'success' ? queryPath('/players/'+id+'/matches',{...filters,limit:SIZE,offset}) : null)
  return <>
    <a href="#players" className="back-link">← Player directory</a>
    {identity.status === 'loading' && <Panel><RequestState status="loading" retry={identity.retry} /></Panel>}
    {identity.status === 'error' && <Panel><RequestState status="error" message={identity.message} retry={identity.retry} /></Panel>}
    {identity.status === 'success' && <div className="player-profile">
      <PageHeader identity="player" eyebrow={'Player profile / ' + id} title={identity.data.name || 'Player ' + id}
        description="Source-backed player performance across recorded matches." />
      <DataFreshness status={stats.status} fetchedAt={stats.fetchedAt}
        onRefresh={()=>refreshResources([stats.resourcePath,history.resourcePath])} />
      <nav className="reference-links" aria-label="Player workflows">
        <a href={playerWorkflow(id,scope,team)}>Player scouting</a>
        <span>{team?'Team '+team+' · ':''}{scope.competition?'Competition '+scope.competition:'All competitions'} · {scope.season?'Season '+scope.season:'All seasons'}</span>
        {(scope.competition || team) && <a href={'#player/'+id}>Clear scope</a>}
      </nav>
      <div className="player-tags">{identity.data.teams.map(t => <a className="team-link" key={t.team_id} href={profileHash('team',t.team_id,scope)}>{t.name || 'Team '+t.team_id}</a>)}{identity.data.positions.length ? identity.data.positions.map(p => <Badge key={p} tone="cyan">{p}</Badge>) :
        <Badge>Position unavailable</Badge>}</div>
      {stats.status === 'loading' && <Panel><RequestState status="loading" retry={stats.retry} /></Panel>}
      {stats.status === 'error' && <Panel><RequestState status="error" message={stats.message} retry={stats.retry} /></Panel>}
      {stats.status === 'success' && <>
        <Panel><SectionHeader eyebrow="Archive participation" title="Playing record" description="Totals across listed matches in the selected scope." />
          <dl className="participation-strip">
            {[
              ['Appearances',playerValue(stats.data.participation.appearances),'Starts or substitutions on'],
              ['Starts',playerValue(stats.data.participation.starts),'Source starting lineups'],
              ['Substituted on',playerValue(stats.data.participation.substituted_on),'Recorded substitutions'],
              ['Substituted off',playerValue(stats.data.participation.substituted_off),'Recorded substitutions'],
              ['Playing time',playingTime(stats.data.participation.playing_seconds),'Event-clock estimate'],
              ['Listed matches',playerValue(stats.data.participation.listed_matches),'Includes unused substitutes'],
            ].map(([label,value,note])=><div key={label}><dt>{label}</dt><dd>{value}</dd><small>{note}</small></div>)}
          </dl>
          <p className="player-note">Playing time uses recorded period boundaries, substitutions and dismissals. Missing boundaries or ambiguous records make estimates unavailable. It includes recorded added time.</p>
          {stats.data.source_coverage && <p className="coverage-warning">{stats.data.source_coverage.reconciled_matches} / {stats.data.source_coverage.selected_matches} listed sources reconciled. Upstream completeness unknown.</p>}
        </Panel>
        <div className="player-metric-grid">{groups.map(group => <Panel key={group.title}>
          <SectionHeader title={group.title} /><dl className="player-metric-list">{group.fields.map(([key,label,digits,suffix]) =>
            <div key={key}><dt>{label}</dt><dd>{playerValue(stats.data.metrics[key], digits, suffix)}
              {stats.data.metric_eligible_matches?.[key] != null && stats.data.exposure &&
                stats.data.metric_eligible_matches[key] < stats.data.exposure.confirmed_appearances &&
                <small> · {stats.data.metric_eligible_matches[key]} / {stats.data.exposure.confirmed_appearances} eligible</small>}
              {stats.data.exposure && key in stats.data.exposure.per_90 && <small> · {playerValue(stats.data.exposure.per_90[key],2)} / 90 est.</small>}</dd></div>)}</dl>
        </Panel>)}</div>
        <Panel><SectionHeader eyebrow="Visual analysis" title="Performance breakdown"
          description="Archive totals. Bars use a separate scale within each category." />
          <PlayerCharts metrics={stats.data.metrics} rows={history.status === 'success' ? history.data.items : []} />
          <p className="player-note">Trend shows the current history page. Missing values remain unavailable. Metric version {stats.data.metric_version}.</p>
          {stats.data.warnings.map(w => <p className="coverage-warning" key={w}>{w}</p>)}
        </Panel>
      </>}
      <Panel><SectionHeader eyebrow="Source matches" title="Match history" description="Listed match records, including unused substitutes." />
        {history.status === 'loading' && <RequestState status="loading" retry={history.retry} />}
        {history.status === 'error' && <RequestState status="error" message={history.message} retry={history.retry} />}
        {history.status === 'success' && <>
          {history.data.items.length ? <DataTable caption="Player match history"
            headings={['Match','Competition','Participation','Time','G / A','Shots / xG','Passes','Defensive actions']}
            rows={history.data.items.map(r => [
              <a href={scopedHash('match/'+r.match_id,scope)}>{r.date || 'Date unavailable'} · {r.opponent_name || 'Opponent unavailable'}</a>,
              r.competition_name || 'Unavailable', appearance(r), playingTime(r.playing_seconds),
              playerValue(r.metrics.goals) + ' / ' + playerValue(r.metrics.assists),
              playerValue(r.metrics.shots) + ' / ' + playerValue(r.metrics.xg,2),
              playerValue(r.metrics.completed_passes) + ' / ' + playerValue(r.metrics.passes_attempted),
              'T ' + playerValue(r.metrics.tackles) + ' · I ' + playerValue(r.metrics.interceptions) +
                ' · R ' + playerValue(r.metrics.recoveries) + ' · C ' + playerValue(r.metrics.clearances) + ' · B ' + playerValue(r.metrics.blocks)
            ])} /> : <StateMessage kind="empty" title="No match history">No listed matches are available.</StateMessage>}
          <div className="player-pagination"><Button disabled={!offset} onClick={() => setOffset(Math.max(0,offset-SIZE))}>Previous</Button>
            <span>{history.data.total ? offset+1 : 0}–{Math.min(offset+SIZE,history.data.total)} of {history.data.total}</span>
            <Button disabled={offset+SIZE >= history.data.total} onClick={() => setOffset(offset+SIZE)}>Next</Button></div>
        </>}
      </Panel>
    </div>}
  </>
}
