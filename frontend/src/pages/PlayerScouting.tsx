import { useState } from 'react'
import { paths } from '../api/client'
import type { Competition, Page, Season } from '../api/client'
import { useResource } from '../api/useResource'
import { DataFreshness } from '../components/DataFreshness'
import { RequestState } from '../components/RequestState'
import { Badge, Button, DataTable, PageHeader, Panel, SearchInput, SectionHeader, SelectField, StateMessage, StatCard } from '../components/ui'
import type { PlayerTeam } from '../features/players/types'
import { defaults, directoryHash, directoryPath, label, playerHash, readFilters, readPlayerHash, reportPath, sorts, value } from '../features/playerScouting/state'
import type { Filters } from '../features/playerScouting/state'
import type { PlayerReport, ScoutPlayer } from '../features/playerScouting/types'
import { SampleDetails } from '../features/comparison/SampleDetails'
import '../features/playerScouting/playerScouting.css'

const options = (items:{value:string;label:string}[]) => items
const groups = [
  ['Attacking',['goals','assists','goal_contribution','shots','shots_on_target','xg','non_penalty_xg']],
  ['Passing',['passes_attempted','completed_passes','key_passes','progressive_passes','crosses','through_balls']],
  ['Defensive',['tackles','interceptions','recoveries','clearances','blocks','fouls_committed','yellow_cards','red_cards']],
] as const

function PlayerCard({ player, filters }: { player:ScoutPlayer; filters:Filters }) {
  return <a className="player-card ps-card" href={playerHash(player.player_id,filters)}>
    <span className="player-id">SOURCE ID {player.player_id}</span>
    <strong>{player.name || 'Player '+player.player_id}</strong>
    <span>{player.teams.map(t => t.name || t.team_id).join(' · ')}</span>
    <div className="player-tags">{player.positions.length ? player.positions.map(p => <Badge key={p} tone="cyan">{p}</Badge>) : <span>Position unavailable</span>}</div>
    <div className="ps-card-stats">{['goals','assists','xg'].map(k => <div key={k}><small>{label(k)}</small><b>{value(player.metrics[k]?.total,k === 'xg' ? 2 : 0)}</b></div>)}</div>
    <small>{player.participation.confirmed_appearances} confirmed appearances · {player.participation.listed_matches} listed</small>
  </a>
}

function Directory() {
  const [filters] = useState(() => readFilters(window.location.hash))
  const [draft,setDraft] = useState(filters)
  const teams = useResource<Page<PlayerTeam>>(paths.playerTeams())
  const competitions = useResource<Page<Competition>>(paths.competitions())
  const seasons = useResource<Page<Season>>(draft.competition ? paths.seasons(Number(draft.competition)) : null)
  const result = useResource<Page<ScoutPlayer>>(directoryPath(filters))
  const change = (patch:Partial<Filters>) => setDraft(d => ({...d,...patch}))
  function apply(f:Filters) { const hash = directoryHash({...f,offset:0}); if (location.hash !== hash) location.hash = hash; else result.retry() }
  return <>
    <PageHeader eyebrow="Analysis / Player intelligence" title="Player Scouting Intelligence"
      description="Explore recorded performances across selected matches, with source-backed coverage." />
    <DataFreshness status={result.status} fetchedAt={result.fetchedAt} onRefresh={result.refresh} />
    <Panel className="ps-filters">
      <SectionHeader eyebrow="Discovery" title="Player directory" />
      <p className="coverage-warning">Metric sorting ranks reconciled sources only. Unranked players follow; upstream completeness is unknown.</p>
      <form onSubmit={e => { e.preventDefault(); apply(draft) }}>
        <div className="ps-grid">
          <SearchInput label="Search player" value={draft.q} onChange={q => change({q})} placeholder="Player name" />
          <SelectField label="Team" value={draft.team} onChange={team => change({team})}
            options={[{value:'',label:'All teams'},...(teams.status === 'success' ? teams.data.items.map(t => ({value:String(t.team_id),label:t.name || String(t.team_id)})) : [])]} />
          <SelectField label="Competition" value={draft.competition} onChange={competition => change({competition,season:''})}
            options={[{value:'',label:'All competitions'},...(competitions.status === 'success' ? competitions.data.items.map(c => ({value:String(c.competition_id),label:c.name || String(c.competition_id)})) : [])]} />
          <SelectField label="Season" value={draft.season} disabled={!draft.competition || seasons.status !== 'success'} onChange={season => change({season})}
            options={[{value:'',label:'All seasons'},...(seasons.status === 'success' ? seasons.data.items.map(s => ({value:String(s.season_id),label:s.name || String(s.season_id)})) : [])]} />
          <div className="field"><label htmlFor="ps-position">Recorded position</label><input id="ps-position" value={draft.position}
            onChange={e => change({position:e.target.value})} placeholder="Exact source position" /></div>
          <div className="field"><label htmlFor="ps-min">Minimum appearances</label><input id="ps-min" type="number" min="0" max="100"
            value={draft.minimum} onChange={e => change({minimum:e.target.value})} /></div>
          <div className="field"><label htmlFor="ps-minutes">Minimum estimated minutes</label><input id="ps-minutes" type="number" min="0" max="20000"
            value={draft.minutes} onChange={e => change({minutes:e.target.value})} placeholder="Any" /></div>
          <SelectField label="Sort by" value={draft.sort} onChange={sort => change({sort})} options={options(sorts.map(s => ({value:s,label:label(s)})))} />
          <SelectField label="Sort order" value={draft.order} onChange={order => change({order})}
            options={[{value:'asc',label:'Ascending'},{value:'desc',label:'Descending'}]} />
        </div>
        <div className="ps-actions"><button className="button button--primary" type="submit">Apply filters</button>
          <Button onClick={() => apply(defaults)}>Clear filters</Button></div>
      </form>
      {[teams,competitions,...(draft.competition ? [seasons] : [])].map((r,i) => r.status === 'error' &&
        <RequestState key={i} status="error" message={r.message} retry={r.retry} />)}
    </Panel>
    {result.status === 'loading' && <RequestState status="loading" retry={result.retry} />}
    {result.status === 'error' && <RequestState status="error" message={result.message} retry={result.retry} />}
    {result.status === 'success' && <section className="ps-results">
      <div className="player-results-heading"><strong>{result.data.total} players</strong><span>Recorded appearances</span></div>
      {result.data.items.length ? <div className="player-grid">{result.data.items.map(p => <PlayerCard key={p.player_id} player={p} filters={filters} />)}</div> :
        <StateMessage kind="empty" title="No players found">Adjust the filters and try again.</StateMessage>}
      <div className="player-pagination"><a className="button button--secondary" aria-disabled={!filters.offset}
        href={filters.offset ? directoryHash({...filters,offset:Math.max(0,filters.offset-24)}) : undefined}>Previous</a>
        <span>{result.data.total ? filters.offset+1 : 0}–{Math.min(filters.offset+24,result.data.total)} of {result.data.total}</span>
        <a className="button button--secondary" aria-disabled={filters.offset+24 >= result.data.total}
          href={filters.offset+24 < result.data.total ? directoryHash({...filters,offset:filters.offset+24}) : undefined}>Next</a></div>
    </section>}
  </>
}

function Trend({ report }: { report:PlayerReport }) {
  const [metric,setMetric] = useState('goals')
  const values = report.matches.map(m => m.metrics[metric])
  const max = Math.max(1,...values.filter((v):v is number => v != null))
  return <Panel><SectionHeader title="Match-by-match trend" description="Recorded values in the selected listed matches." />
    <SelectField label="Trend metric" value={metric} onChange={setMetric} options={groups.flatMap(([,keys]) =>
      keys.map(k => ({value:k,label:label(k)})))} />
    <div className="ps-trend">{report.matches.map((m,i) => <div className="ps-trend-row" key={m.match_id}>
      <a href={'#match/'+m.match_id}>{m.date || m.match_id} · {m.opponent_name || m.opponent_id}</a>
      <div className="ps-track"><i style={{width: (values[i] == null ? 0 : 100*values[i]/max)+'%'}} /></div>
      <b>{value(values[i],metric === 'xg' || metric === 'non_penalty_xg' ? 2 : 0)}</b>
    </div>)}</div>
  </Panel>
}

function Report({ id, filters, selected }: { id:number; filters:Filters; selected:number[] }) {
  const result = useResource<PlayerReport>(reportPath(id,filters,selected))
  const [chosen,setChosen] = useState<number[]|null>(null)
  if (result.status === 'loading') return <RequestState status="loading" retry={result.retry} />
  if (result.status === 'error') return <RequestState status="error" message={result.message} retry={result.retry} />
  const r = result.data, ids = chosen ?? r.matches.map(m => m.match_id)
  function toggle(mid:number) { setChosen(ids.includes(mid) ? ids.filter(v => v !== mid) : [...ids,mid]) }
  return <>
    <PageHeader eyebrow="Analysis / Player scouting" title={r.name || 'Player '+id}
      description="Cross-match performance and evidence from the selected source records." />
    <DataFreshness status={result.status} fetchedAt={result.fetchedAt} onRefresh={result.refresh} />
    <div className="ps-actions"><a href={directoryHash(filters)}>Back to scouting directory</a><a href={'#player/'+id}>Open player profile</a></div>
    <Panel className="ps-filters"><SectionHeader title="Match selection" description="Only matches listing this player are available." />
      <div className="ps-selection">{r.matches.map(m => <label key={m.match_id}><input type="checkbox" checked={ids.includes(m.match_id)}
        onChange={() => toggle(m.match_id)} />{m.date || m.match_id} · {m.team_name || m.team_id} vs {m.opponent_name || m.opponent_id}</label>)}</div>
      <div className="ps-actions"><Button variant="primary" disabled={!ids.length} onClick={() => {
        if (ids.length === r.matches.length) result.retry()
        else location.hash = playerHash(id,filters,ids)
      }}>Apply match selection</Button>
      {selected.length > 0 && <a href={playerHash(id,filters)}>Reset match scope</a>}</div>
    </Panel>
    <Panel className="ps-coverage"><SectionHeader title="Appearance coverage" />
      <div className="ps-grid">{[
        ['Confirmed appearances',String(r.participation.confirmed_appearances)],
        ['Listed matches',String(r.participation.listed_matches)],
        ['Starts',value(r.participation.starts)],
        ['Estimated minutes',value(r.participation.playing_seconds == null ? null : r.participation.playing_seconds/60,1)],
      ].map(([k,v]) => <StatCard key={k} label={k} value={v} note="Selected scope" />)}</div>
      <SampleDetails context={r.sample_context} exposure={r.exposure} />
      {r.warnings.map(w => <p className="scout-note" key={w}>{w}</p>)}
      {r.participation.unknown_appearances > 0 && <p className="coverage-warning">Some appearances could not be classified.</p>}
    </Panel>
    {groups.map(([title,keys]) => <Panel key={title}><SectionHeader title={title+' breakdown'} />
      <DataTable caption={title+' player metrics'} headings={['Metric','Total','Per appearance','Per 90 est.','Eligible','Range / SD']}
        rows={keys.map(k => { const m = r.metrics[k], c = r.consistency[k], digits = k.includes('xg') ? 2 : 1
          return [label(k),value(m?.total,k.includes('xg') ? 2 : 0),value(m?.per_appearance,digits),
            value(r.exposure?.per_90[k],2),
            m ? m.eligible_matches+' / '+m.appearances : 'Unavailable',
            c ? value(c.minimum,digits)+'–'+value(c.maximum,digits)+' / '+value(c.population_sd,digits) : 'Unavailable'] })} />
      {title === 'Passing' && <p>Pass completion: {value(r.derived.pass_completion_pct,1)}{r.derived.pass_completion_pct != null ? '%' : ''}</p>}
    </Panel>)}
    <Trend report={r} />
    <Panel><SectionHeader title="Consistency findings" description="Rules require at least two eligible appearances." />
      {!r.findings.length && <StateMessage kind="empty" title="No recurring findings">The selected evidence does not meet the rule thresholds.</StateMessage>}
      {r.findings.map(f => <article className="ps-finding" key={f.metric}><h3>{f.title}</h3>
        <p>{f.eligible_matches} / {f.selected_appearances} eligible appearances · {f.rule}</p>
        <ul>{f.evidence.map(e => <li key={e.match_id}><a href={'#match/'+e.match_id}>Match {e.match_id}</a> · {label(f.metric)} {e.value}</li>)}</ul>
      </article>)}
    </Panel>
    <Panel><SectionHeader title="Source evidence" />
      <DataTable caption="Player source matches" headings={['Match','Position','Participation','Estimated minutes','Source revision']}
        rows={r.matches.map(m => [<a href={'#match/'+m.match_id}>{m.date || m.match_id} vs {m.opponent_name || m.opponent_id}</a>,
          m.positions.join(', ') || 'Unavailable',m.appearance_status === 'unknown' ? 'Unavailable' :
          m.appearance_status === 'confirmed' && m.started !== true && m.substituted_on !== true ? 'Confirmed · role unavailable' : m.started === true ? 'Started' : m.substituted_on === true ? 'Substitute' :
          m.started === false && m.substituted_on === false ? 'Listed only' : 'Unavailable',
          value(m.playing_seconds == null ? null : m.playing_seconds/60,1),
          <span title={m.snapshot_fingerprint || ''}>{m.source_revision || 'Unavailable'}</span>])} />
      {r.matches.flatMap(m => m.warnings.map(w => <p className="scout-note" key={m.match_id+w}>Match {m.match_id} · {w}</p>))}
    </Panel>
  </>
}

export function PlayerScouting() {
  const state = readPlayerHash(window.location.hash)
  return state.id ? <Report id={state.id} filters={state.filters} selected={state.matches} /> : <Directory />
}
