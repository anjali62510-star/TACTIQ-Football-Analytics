import { useState } from 'react'
import { scopedHash } from '../features/workspace/state'
import { queryPath, paths } from '../api/client'
import type { Page, Season } from '../api/client'
import { refreshResourceScope, useResource } from '../api/useResource'
import { DataFreshness } from '../components/DataFreshness'
import { RequestState } from '../components/RequestState'
import { Button, DataTable, PageHeader, Panel, SearchInput, SectionHeader, SelectField, StateMessage, StatCard } from '../components/ui'
import { competitionHash, competitionPath, label, readCompetition, sorts, tabs, value } from '../features/competition/state'
import type { Kind, Scope, Tab } from '../features/competition/state'
import type { CompetitionItem, Overview, BoardPage, CompetitionMatch, Trends } from '../features/competition/types'
import '../features/competition/competition.css'

const SIZE=20
function Feedback<T>({ resource }: { resource:ReturnType<typeof useResource<T>> }) {
  if(resource.status === 'loading') return <RequestState status="loading" retry={resource.retry} />
  if(resource.status === 'error') return <RequestState status="error" message={resource.message} retry={resource.retry} />
  return null
}
function go(scope:Scope) {
  const hash=competitionHash(scope)
  if(window.location.hash !== hash) window.location.hash=hash
}
function Pagination({ offset,total,change,size=SIZE }: { offset:number; total:number; change:(n:number)=>void; size?:number }) {
  return <div className="competition-pagination"><Button disabled={!offset} onClick={()=>change(Math.max(0,offset-size))}>Previous</Button>
    <span>{total ? offset+1 : 0}–{Math.min(total,offset+size)} of {total}</span>
    <Button disabled={offset+size>=total} onClick={()=>change(offset+size)}>Next</Button></div>
}

function Discovery({ scope }: { scope:Scope }) {
  const [draft,setDraft]=useState('')
  const [q,setQ]=useState('')
  const [offset,setOffset]=useState(0)
  const result=useResource<Page<CompetitionItem>>(queryPath('/competition-intelligence',{q:q || undefined,limit:12,offset}))
  return <Panel className="competition-discovery"><SectionHeader eyebrow="Archive" title="Competition explorer"
    description="Search imported competitions and seasons." />
    <form className="competition-search" onSubmit={e=>{e.preventDefault();setQ(draft.trim());setOffset(0)}}>
      <SearchInput label="Search competitions" value={draft} onChange={setDraft} placeholder="Competition or season" />
      <Button variant="primary" onClick={()=>{setQ(draft.trim());setOffset(0)}}>Search</Button>
    </form>
    <Feedback resource={result} />
    {result.status === 'success' && <>
      {!result.data.items.length && <StateMessage kind="empty" title="No competitions found">Try another search.</StateMessage>}
      <div className="competition-cards">{result.data.items.map(c=><button type="button" className="competition-card" key={c.competition_id}
        aria-pressed={scope.competition===c.competition_id} onClick={()=>go({...scope,competition:c.competition_id,season:null,tab:'overview'})}>
        <small>COMPETITION {c.competition_id}</small><strong>{c.name || 'Competition '+c.competition_id}</strong>
        <span>{c.matches} imported matches · {c.seasons.length} seasons</span>
        <span>{c.seasons.map(s=>(s.name || s.season_id)+' · '+s.event_matches+'/'+s.matches+' with events').join(' | ')}</span>
      </button>)}</div>
      <Pagination offset={offset} total={result.data.total} change={setOffset} size={12} />
    </>}
  </Panel>
}

function OverviewPanel({ data }: { data:Overview }) {
  const keys=['goals_scored','shots','xg','non_penalty_xg']
  return <div className="competition-content">
    <Panel><SectionHeader eyebrow="Imported sample" title={data.competition_name || 'Competition'}
      description={data.matches+' matches · '+data.teams+' teams · '+data.listed_players+' listed players'} />
      <div className="competition-cards">{keys.map(k=><StatCard key={k} label={label(k)} value={value(data.metrics[k]?.total,2)}
        note={value(data.metrics[k]?.per_match,2)+' per match · '+data.metrics[k]?.eligible_matches+'/'+data.matches+' eligible'} />)}</div>
      {data.coverage && <p className="coverage-warning">{data.coverage.reconciled_matches} / {data.coverage.selected_matches} parsed sources reconciled
        {' · '}{data.coverage.unknown_matches} legacy unverified · {data.coverage.incomplete_matches} inconsistent
        {' · '}{data.coverage.unavailable_matches} unavailable. Upstream completeness unknown.</p>}
      {data.warnings.map(w=><p className="coverage-warning" key={w}>{w}</p>)}
      <p>Classified pass completion · {value(data.pass_completion_pct,1)}{data.pass_completion_pct != null ? '%' : ''}</p>
    </Panel>
    <Panel><SectionHeader title="Home and away comparison" description="Each venue contains one team per selected match." />
      <DataTable caption="Venue metrics" headings={['Venue','Matches','Goals','Shots','xG','Pass completion']}
        rows={['home','away'].map(side=>{const v=data.venues[side];return [side,v.matches,
          ...['goals_scored','shots','xg'].map(k=>value(v.metrics[k]?.per_match,2)+' / match'),
          value(v.derived.pass_completion_pct,1)+(v.derived.pass_completion_pct != null ? '%' : '')]})} />
    </Panel>
    <Panel><SectionHeader title="Match outcomes" description="Home-team outcomes use the recorded match score." />
      <div className="competition-cards">{Object.entries(data.outcomes).map(([k,v])=><StatCard key={k} label={label(k)}
        value={String(v)} note="Selected matches" />)}</div></Panel>
  </div>
}

function Boards({ scope }: { scope:Scope }) {
  const [kind,setKind]=useState<Kind>('team')
  const [sort,setSort]=useState('goals_scored')
  const [order,setOrder]=useState('desc')
  const [search,setSearch]=useState('')
  const [minimum,setMinimum]=useState('0')
  const [query,setQuery]=useState({q:'',min:0})
  const [offset,setOffset]=useState(0)
  const result=useResource<BoardPage>(competitionPath(scope,'/leaderboards',{kind,sort,order,q:query.q || undefined,
    min_appearances:query.min,limit:SIZE,offset}))
  function changeKind(k:Kind) { setKind(k);setSort(sorts[k][0]);setOffset(0);setQuery({q:'',min:0});setSearch('');setMinimum('0') }
  const columns=[...new Set([sort,...(kind==='team'?['goals_scored','shots','xg','pass_completion_pct']:
    ['goals','assists','shots','xg','key_passes','tackles'])])]
  return <Panel className="competition-content"><SectionHeader title="Leaderboards"
    description="Sorted by recorded metrics in the selected sample. Unavailable values appear last." />
    <div className="competition-actions">{(['team','player'] as const).map(k=><Button key={k} variant={kind===k?'primary':'secondary'}
      onClick={()=>changeKind(k)}>{k==='team'?'Teams':'Players'}</Button>)}</div>
    <form onSubmit={e=>{e.preventDefault();setQuery({q:search.trim(),min:Number(minimum)});setOffset(0)}}>
      <div className="competition-filters">
        <SearchInput label="Search leaderboard" value={search} onChange={setSearch} />
        <SelectField label="Sort metric" value={sort} onChange={v=>{setSort(v);setOffset(0)}}
          options={sorts[kind].map(k=>({value:k,label:label(k)}))} />
        <SelectField label="Sort order" value={order} onChange={v=>{setOrder(v);setOffset(0)}}
          options={[{value:'desc',label:'Descending'},{value:'asc',label:'Ascending'}]} />
        <div className="field"><label htmlFor="competition-min">Minimum appearances</label>
          <input id="competition-min" type="number" min="0" value={minimum} onChange={e=>setMinimum(e.target.value)} /></div>
      </div><div className="competition-actions"><button type="submit" className="button button--primary">Apply filters</button></div>
    </form>
    <p className="coverage-warning">Only reconciled parsed sources are ranked. Unranked rows follow; upstream completeness remains unknown.</p>
    <Feedback resource={result} />
    {result.status === 'success' && <>
      {!result.data.items.length ? <StateMessage kind="empty" title="No leaderboard entries">Adjust the filters.</StateMessage> :
      <div className="table-scroll"><table><caption className="sr-only">Competition leaderboard</caption>
        <thead><tr><th scope="col">Name</th><th scope="col">Appearances</th>{columns.map(k=>
          <th scope="col" key={k} aria-sort={sort===k ? (order==='asc'?'ascending':'descending') : 'none'}>
            <button type="button" className="competition-sort" onClick={()=>{
              setSort(k);setOrder(sort===k && order==='desc'?'asc':'desc');setOffset(0)
            }}>{label(k)} {sort===k ? (order==='asc'?'↑':'↓') : ''}</button></th>)}</tr></thead>
        <tbody>{result.data.items.map(r=><tr key={r.id}><td><a href={'#'+kind+'/'+r.id}>{r.name || kind+' '+r.id}</a>{r.ranking_eligible === false && <small> · Unranked</small>}</td>
          <td>{value(r.appearances,0)}</td>{columns.map(k=><td key={k}>{value(r.metrics[k],2)}</td>)}</tr>)}</tbody>
      </table></div>}
      <Pagination offset={offset} total={result.data.total} change={setOffset} />
    </>}
  </Panel>
}

function TrendPanel({ scope }: { scope:Scope }) {
  const result=useResource<Trends>(competitionPath(scope,'/trends'))
  const [metric,setMetric]=useState('goals_scored')
  if(result.status !== 'success') return <Feedback resource={result} />
  const selected=result.data.measures.find(m=>m.metric===metric) || result.data.measures[0]
  const max=Math.max(1,...selected.evidence.flatMap(e=>e.value == null ? [] : [e.value]))
  return <Panel className="competition-content"><SectionHeader title="Observed trends"
    description="Historical differences describe the selected sample. They do not establish causation." />
    <SelectField label="Trend measure" value={selected.metric} onChange={setMetric}
      options={result.data.measures.map(m=>({value:m.metric,label:label(m.metric)}))} />
    {result.data.coverage && <p className="coverage-warning">{result.data.coverage.reconciled_matches} / {result.data.coverage.selected_matches} parsed sources reconciled. Upstream completeness unknown.</p>}
    <p>Observed value · {value(selected.value,2)} · {selected.formula} · {selected.eligible_matches} / {selected.selected_matches} eligible matches</p>
    <div className="competition-trends">{selected.evidence.map(e=><div className="competition-trend-row" key={e.match_id}>
      <a href={scopedHash('match/'+e.match_id,scope)}>Match {e.match_id}</a>
      <div className="competition-track" aria-hidden="true"><i style={{width:(e.value == null ? 0 : 100*e.value/max)+'%'}} /></div>
      <strong>{value(e.value,2)}</strong></div>)}</div>
    <h3>First and second half comparison</h3>
    <DataTable caption="Half comparison" headings={['Metric','First half','Second half']}
      rows={['shots','shot_goals','progressive_passes'].map(k=>[label(k),
        ...['1','2'].map(p=>value(result.data.measures.find(m=>m.metric===k+'_period_'+p)?.value,2))])} />
    <p>Values are per selected match. Extra time and shootouts are excluded from this comparison.</p>
    {!selected.evidence.length && <StateMessage kind="empty" title="No trend evidence">Select a scope with imported matches.</StateMessage>}
  </Panel>
}

function MatchDirectory({ scope }: { scope:Scope }) {
  const [offset,setOffset]=useState(0)
  const result=useResource<Page<CompetitionMatch>>(competitionPath(scope,'/matches',{limit:SIZE,offset}))
  return <Panel className="competition-content"><SectionHeader title="Match directory" />
    <Feedback resource={result} />
    {result.status === 'success' && <>
      {!result.data.items.length ? <StateMessage kind="empty" title="No matches found">Change the season.</StateMessage> :
      <DataTable caption="Competition matches" headings={['Match','Date','Season','Data']}
        rows={result.data.items.map(m=>[<a href={scopedHash('match/'+m.match_id,scope)}>{m.home_team_name || m.home_team_id} vs {m.away_team_name || m.away_team_id}</a>,
          m.date || 'Unavailable',m.season_name || m.season_id,m.has_events ? 'Events available' : 'Events unavailable'])} />}
      <Pagination offset={offset} total={result.data.total} change={setOffset} />
    </>}
  </Panel>
}

export function CompetitionIntelligence() {
  const scope=readCompetition(window.location.hash)
  const seasons=useResource<Page<Season>>(scope.competition ? paths.seasons(scope.competition) : null)
  const overview=useResource<Overview>(competitionPath(scope))
  const names:Record<Tab,string>={overview:'Overview',leaderboards:'Leaderboards',trends:'Trends',matches:'Matches'}
  return <>
    <PageHeader eyebrow="Analysis / Tournament workspace" title="Competition Intelligence"
      description="Explore imported competition samples, leaderboards and evidence-backed trends." />
    {scope.competition && <DataFreshness status={overview.status} fetchedAt={overview.fetchedAt}
      onRefresh={()=>refreshResourceScope('/competition-intelligence/'+scope.competition+'/', [overview.resourcePath])} />}
    <div className={scope.competition ? "competition-workbench" : "competition-workbench competition-workbench--discovery"}>
    <Discovery scope={scope} />
    {scope.competition && <Panel className="competition-content">
      <SectionHeader eyebrow="Scope" title={overview.status === 'success' ? overview.data.competition_name || 'Competition' : 'Competition selection'} />
      <a href={scopedHash('matches',scope)}>Open in Match Explorer</a>
      <p className="coverage-warning">Imported match sample only. Tournament completeness is unknown.</p>
      <SelectField label="Season" value={scope.season ? String(scope.season) : ''} disabled={seasons.status !== 'success'}
        onChange={v=>go({...scope,season:v?Number(v):null})}
        options={[{value:'',label:'All imported seasons'},...(seasons.status === 'success' ? seasons.data.items.map(s=>({
          value:String(s.season_id),label:s.name || String(s.season_id)})) : [])]} />
      {seasons.status === 'error' && <Feedback resource={seasons} />}
      <div className="competition-actions" aria-label="Competition sections">
        {tabs.map(t=><Button key={t} variant={scope.tab===t?'primary':'secondary'} aria-pressed={scope.tab===t}
          onClick={()=>go({...scope,tab:t})}>{names[t]}</Button>)}
      </div>
    </Panel>}
    </div>
    {scope.competition && scope.tab==='overview' && <>
      <Feedback resource={overview} />{overview.status==='success' && <OverviewPanel data={overview.data} />}</>}
    {scope.competition && scope.tab==='leaderboards' && <Boards key={String(scope.competition)+':'+scope.season} scope={scope} />}
    {scope.competition && scope.tab==='trends' && <TrendPanel scope={scope} />}
    {scope.competition && scope.tab==='matches' && <MatchDirectory key={String(scope.competition)+':'+scope.season} scope={scope} />}
  </>
}
