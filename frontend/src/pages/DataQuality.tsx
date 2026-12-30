import { useState } from 'react'
import { apiHref, postJson, queryPath } from '../api/client'
import { useResource } from '../api/useResource'
import { DataFreshness } from '../components/DataFreshness'
import { RequestState } from '../components/RequestState'
import { Badge, Button, DataTable, PageHeader, Panel, SearchInput, SectionHeader, SelectField, StateMessage, StatCard, Tabs } from '../components/ui'
import type { Entity, Issue, Overview, Page, Provenance, Reliability, Report, Run } from '../features/quality/types'
import '../features/quality/quality.css'

const base='/data-quality'
const tabs=[{id:'overview',label:'Overview'},{id:'issues',label:'Issues'},{id:'reliability',label:'Reliability'},
  {id:'provenance',label:'Provenance'},{id:'history',label:'Run history'}]
const entities:Entity[]=['competition','season','match','team','player','event','ingestion_run']
const pretty=(v:string)=>v.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase())
const number=(n:number|null|undefined)=>n==null?'Unavailable':n.toLocaleString()
const tone=(s:string):'amber'|'violet'|'cyan'=>s==='critical'?'amber':s==='warning'?'violet':'cyan'
function Feedback({resource}:{resource:{status:string; message?:string; retry:()=>void}}) {
  if(resource.status==='loading') return <RequestState status="loading" retry={resource.retry} />
  if(resource.status==='error') return <RequestState status="error" message={resource.message} retry={resource.retry} />
  return null
}
function Empty({title,children}:{title:string;children:string}) {
  return <StateMessage kind="empty" title={title}>{children}</StateMessage>
}
function OverviewPanel({data,run}:{data:Overview;run:string|null}) {
  const report=useResource<Report>(run?queryPath(base+'/report',{run_id:run}):null)
  return <div className="quality-stack">
    <Panel><SectionHeader eyebrow="Imported dataset" title="Source coverage" description="Counts reflect the local canonical database." />
      <div className="quality-cards">{Object.entries(data.counts).map(([k,v])=><StatCard key={k} label={pretty(k)}
        value={number(v)} note="Imported records" />)}</div>
      <dl className="source-facts">
        <div><dt>Matches with provenance</dt><dd>{number(data.matches_with_provenance)} / {number(data.counts.matches)}</dd></div>
        <div><dt>Source revisions</dt><dd>{data.source_revisions.length?data.source_revisions.join(', '):'Unavailable'}</dd></div>
        <div><dt>Latest recorded ingestion</dt><dd>{data.latest_ingestion_at || 'Unavailable'}</dd></div>
        <div><dt>Failed ingestion status</dt><dd>{data.ingestion_status==null?'Unavailable in the current ingestion records':'Available'}</dd></div>
      </dl>
    </Panel>
    <Panel><SectionHeader title="Field coverage" description="Present values divided by records in each source table." />
      <div className="quality-bars">{Object.entries(data.coverage).map(([k,v])=><div key={k}>
        <div className="quality-bar-label"><strong>{pretty(k)}</strong><span>{number(v.present)} / {number(v.total)}</span></div>
        {v.total?<progress aria-label={pretty(k)} value={v.present} max={v.total} />:<span>Unavailable</span>}
      </div>)}</div>
      <p>Missing optional event fields can be expected in StatsBomb data.</p>
    </Panel>
    <Panel><SectionHeader title="Validation summary" description="Issue groups from the selected validation run." />
      {!run?<Empty title="No validation run">Run validation to inspect deterministic checks.</Empty>:
        report.status!=='success'?<Feedback resource={report} />:<>
          <div className="quality-cards severity-summary">{Object.entries(report.data.severity_counts).map(([k,v])=>
            <div key={k} className={'severity-item severity-item--'+k}><span>{pretty(k)}</span><strong>{number(v)}</strong><small>Issue groups</small></div>)}</div>
          <p>Validated {report.data.match_ids.length} matches · {report.data.generated_at}</p>
          <DataTable caption="Match coverage" headings={['Match','Events','Shots','Passes','Missing xG','Unclassified passes']}
            rows={report.data.audits.map(a=>[<a href={'#match/'+a.match_id}>{a.match_id}</a>,number(a.events),
              number(a.shots),number(a.passes),number(a.missing_xg),number(a.unknown_passes)])} />
        </>}
    </Panel>
  </div>
}
function Issues({run}:{run:string|null}) {
  const [severity,setSeverity]=useState(''),[q,setQ]=useState(''),[draft,setDraft]=useState('')
  const [sort,setSort]=useState('severity'),[order,setOrder]=useState('asc'),[offset,setOffset]=useState(0)
  const res=useResource<Page<Issue>>(run?queryPath(base+'/issues',{run_id:run,severity:severity||undefined,
    q:q||undefined,sort,order,limit:20,offset}):null)
  return <Panel><SectionHeader title="Integrity issues" description="Severity describes the rule, with counts grouped by match and rule." />
    {!run?<Empty title="No validation run">Run validation first.</Empty>:<>
      <form className="quality-filters" onSubmit={e=>{e.preventDefault();setQ(draft.trim());setOffset(0)}}>
        <SearchInput label="Search issues" value={draft} onChange={setDraft} />
        <SelectField label="Severity" value={severity} onChange={v=>{setSeverity(v);setOffset(0)}}
          options={['','critical','warning','informational'].map(v=>({value:v,label:v?pretty(v):'All severities'}))} />
        <SelectField label="Sort issues" value={sort} onChange={v=>{setSort(v);setOffset(0)}}
          options={['severity','rule','count'].map(v=>({value:v,label:pretty(v)}))} />
        <SelectField label="Sort order" value={order} onChange={v=>{setOrder(v);setOffset(0)}}
          options={[{value:'asc',label:'Ascending'},{value:'desc',label:'Descending'}]} />
        <button type="submit" className="button button--primary">Search</button>
      </form>
      {res.status!=='success'?<Feedback resource={res} />:!res.data.items.length?
        <Empty title="No matching issues">Adjust the filters or run validation again.</Empty>:<>
          <DataTable caption="Validation issues" headings={['Severity','Rule','Scope','Count','Investigation']}
            rows={res.data.items.map(i=>[<Badge tone={tone(i.severity)}>{pretty(i.severity)}</Badge>,
              <span><strong>{pretty(i.rule)}</strong><br />{i.description}</span>,
              i.match_id?<a href={'#match/'+i.match_id}>{i.match_id}</a>:i.entity,number(i.count),
              <span>{i.investigation}<small className="quality-ids">{i.source_ids.join(', ')}</small></span>])} />
          <div className="quality-actions"><Button disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-20))}>Previous</Button>
            <span>{offset+1}–{Math.min(offset+20,res.data.total)} of {res.data.total}</span>
            <Button disabled={offset+20>=res.data.total} onClick={()=>setOffset(offset+20)}>Next</Button></div>
        </>}
    </>}
  </Panel>
}
function ReliabilityPanel({run}:{run:string|null}) {
  const res=useResource<Reliability>(run?queryPath(base+'/reliability',{run_id:run}):null)
  return <Panel><SectionHeader title="Analytics reliability" description="Input coverage and reconciliation for the selected validation run." />
    {!run?<Empty title="No validation run">Run validation to audit analytics coverage.</Empty>:
      res.status!=='success'?<Feedback resource={res} />:<div className="quality-cards">
        {res.data.modules.map(m=><article className="quality-module" key={m.module}><h3>{m.module}</h3>
          <Badge tone={m.calculation_available?'cyan':'amber'}>{m.calculation_available==null?'Unavailable':m.calculation_available?'Inputs available':'Inputs incomplete'}</Badge>
          <dl><dt>Source matches</dt><dd>{m.source_matches} / {m.sample_size}</dd>
            <dt>Observations</dt><dd>{number(m.available_observations)}</dd>
            <dt>Missing required fields</dt><dd>{number(m.missing_required_fields)}</dd>
            <dt>Unclassified</dt><dd>{number(m.unavailable_classifications)}</dd></dl>
          <p>Methodology · {m.methodology}</p>
          {m.limitations.map(l=><p key={l}>{l}</p>)}
        </article>)}
      </div>}
  </Panel>
}
function ProvenancePanel() {
  const [entity,setEntity]=useState<Entity>('match'),[id,setId]=useState(''),[lookup,setLookup]=useState(''),[offset,setOffset]=useState(0)
  const res=useResource<Provenance>(lookup?base+'/provenance/'+lookup+'?limit=20&offset='+offset:null)
  return <Panel><SectionHeader title="Provenance explorer" description="Look up source IDs and their recorded match ingestion lineage." />
    <form className="quality-filters" onSubmit={e=>{e.preventDefault();setLookup(entity+'/'+encodeURIComponent(id.trim()));setOffset(0)}}>
      <SelectField label="Entity type" value={entity} onChange={v=>setEntity(v as Entity)}
        options={entities.map(v=>({value:v,label:pretty(v)}))} />
      <SearchInput label="Source identifier" value={id} onChange={setId} placeholder="Numeric ID or UUID" />
      <button className="button button--primary" type="submit" disabled={!id.trim()}>Find source</button>
    </form>
    {lookup && (res.status!=='success'?<Feedback resource={res} />:<>
      {res.data.records.map((r,i)=><article key={i} className="quality-module"><h3>Source record {offset+i+1}</h3>
        <dl>{Object.entries(r.identifiers).map(([k,v])=><div key={k}><dt>{pretty(k)}</dt><dd>{v??'Unavailable'}</dd></div>)}</dl>
        {r.source?<dl>{Object.entries(r.source).map(([k,v])=><div key={k}><dt>{pretty(k)}</dt><dd>{v??'Unavailable'}</dd></div>)}</dl>:
          <p>No match ingestion provenance recorded.</p>}
        <div className="quality-actions">{r.links.map(l=><a key={l.href} href={l.href}>{l.label}</a>)}</div>
      </article>)}
      <div className="quality-actions"><Button disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-20))}>Previous</Button>
        <span>{res.data.total} records</span><Button disabled={offset+20>=res.data.total} onClick={()=>setOffset(offset+20)}>Next</Button></div>
    </>)}
  </Panel>
}
function History({select}:{select:(id:string)=>void}) {
  const [offset,setOffset]=useState(0)
  const res=useResource<Page<Run>>(queryPath(base+'/validation-runs',{limit:20,offset}))
  return <Panel><SectionHeader title="Validation history" description="Compare runs only when their scope and rule version match." />
    {res.status!=='success'?<Feedback resource={res} />:!res.data.items.length?<Empty title="No runs recorded">Run validation to create a report.</Empty>:<>
      <DataTable caption="Validation runs" headings={['Generated','Scope','Critical','Warnings','Information','Change','Report']}
        rows={res.data.items.map(r=>[r.generated_at,r.match_id??'Dataset',r.severity_counts.critical,
          r.severity_counts.warning,r.severity_counts.informational,r.comparison?
            '+'+r.comparison.new+' / −'+r.comparison.resolved+' / '+r.comparison.changed+' changed':'Unavailable',
          <Button onClick={()=>select(r.run_id)}>View run</Button>])} />
      <div className="quality-actions"><Button disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-20))}>Previous</Button>
        <Button disabled={offset+20>=res.data.total} onClick={()=>setOffset(offset+20)}>Next</Button></div>
    </>}
  </Panel>
}
export function DataQuality() {
  const [tab,setTab]=useState('overview'),[selected,setSelected]=useState<string|null>(null)
  const [refresh,setRefresh]=useState(0),[scope,setScope]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('')
  const overview=useResource<Overview>(base+'/overview?refresh='+refresh)
  const run=selected || (overview.status==='success'?overview.data.latest_run?.run_id:null) || null
  async function validate() {
    if(scope && (!/^\d+$/.test(scope) || !Number.isSafeInteger(Number(scope)) || Number(scope)<1)) {
      setError('Enter a positive match ID or leave the scope empty.');return
    }
    setBusy(true);setError('')
    try {
      const report=await postJson<Report>(base+'/validate'+(scope?'?match_id='+scope:''))
      setSelected(report.run_id);setRefresh(n=>n+1);setTab('overview')
    } catch(e) {setError(e instanceof Error?e.message:'Validation failed.')}
    finally {setBusy(false)}
  }
  return <div className="quality-workspace">
    <PageHeader eyebrow="Reference workspace" title="Data Quality & Reliability"
      description="Inspect source coverage, deterministic integrity checks and analytics traceability." />
    <DataFreshness status={overview.status} fetchedAt={overview.fetchedAt} onRefresh={overview.refresh} />
    <Panel className="quality-controls"><div className="quality-filters">
      <SearchInput label="Match ID (optional)" value={scope} onChange={setScope} placeholder="Entire dataset" />
      <Button variant="primary" disabled={busy} onClick={validate}>{busy?'Validating…':'Run validation'}</Button>
      {run && <><a className="button button--secondary" href={apiHref(queryPath(base+'/report',{run_id:run,format:'json'}))}
        download="tactiq-quality-report.json">Export JSON</a>
        <a className="button button--secondary" href={apiHref(queryPath(base+'/report',{run_id:run,format:'csv'}))}
          download="tactiq-quality-report.csv">Export CSV</a></>}
    </div>{error && <p role="alert">{error}</p>}
      <p>Validation reads source records and saves a separate report.{selected?' A historical or selected run is displayed.':''}</p>
      {selected && <Button onClick={()=>setSelected(null)}>Use latest run</Button>}
    </Panel>
    <Tabs id="quality" items={tabs} value={tab} onChange={setTab} />
    <div role="tabpanel" id="quality-panel" aria-labelledby={'quality-'+tab} className="quality-tab">
      {tab==='overview' && (overview.status==='success'?<OverviewPanel data={overview.data} run={run} />:<Feedback resource={overview} />)}
      {tab==='issues' && <Issues key={run||'none'} run={run} />}
      {tab==='reliability' && <ReliabilityPanel key={run||'none'} run={run} />}
      {tab==='provenance' && <ProvenancePanel />}
      {tab==='history' && <History select={id=>{setSelected(id);setTab('issues')}} />}
    </div>
  </div>
}
