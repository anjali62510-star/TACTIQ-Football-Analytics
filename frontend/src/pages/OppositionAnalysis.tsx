import { useEffect, useState } from 'react'
import { paths } from '../api/client'
import type { Page, Competition, Season } from '../api/client'
import { useResource } from '../api/useResource'
import { DataFreshness } from '../components/DataFreshness'
import { RequestState } from '../components/RequestState'
import { Badge, Button, DataTable, PageHeader, Panel, SectionHeader, SelectField, StateMessage, StatCard } from '../components/ui'
import type { TeamDirectoryItem } from '../features/teams/types'
import { catalogPath, metricLabel, metricText } from '../features/scouting/state'
import { emptyScope } from '../features/scouting/types'
import type { Scope, ScopeMatch } from '../features/scouting/types'
import { Fingerprints, MatchTrend } from '../features/scouting/ScoutingCharts'
import { SampleDetails } from '../features/comparison/SampleDetails'
import { AIExplanation } from '../features/insights/AIExplanation'
import { oppositionHash, oppositionPath, readOpposition } from '../features/opposition/state'
import type { OppositionReport } from '../features/opposition/types'
import { PreparationDocument } from '../features/opposition/PreparationDocument'
import { scopedHash } from '../features/workspace/state'
import '../features/scouting/scouting.css'
import '../features/brief/brief.css'
import '../features/opposition/opposition.css'

const groups = [
  ['Attacking',['goals_scored','shots','shots_on_target','xg','non_penalty_xg']],
  ['Passing',['passes_attempted','completed_passes','key_passes','progressive_passes','through_balls','crosses']],
  ['Defensive',['tackles','interceptions','recoveries','clearances','blocks','fouls_committed','yellow_cards','red_cards']],
] as const

function Analysis({ report, scope }: { report:OppositionReport; scope:Scope }) {
  const s = report.scouting
  return <div className="opposition-result">
    <Panel><SectionHeader eyebrow="Historical sample" title={report.team_name || 'Opponent '+report.team_id}
      description={s.selected_matches+' selected of '+report.available_matches+' available in scope'} />
      <div className="scout-cards">
        {['goals_scored','shots','xg','non_penalty_xg'].map(k => <StatCard key={k} label={metricLabel(k)}
          value={metricText(s.metrics[k]?.per_match,2)} note="Per selected match" />)}
      </div>
      <SampleDetails context={s.sample_context} />
      {s.warnings.map(w => <p className="coverage-warning" key={w}>{w}</p>)}
      <div className="opposition-actions"><a href={scopedHash('team/'+report.team_id,{competition:scope.competition?Number(scope.competition):null,season:scope.season?Number(scope.season):null})}>Open team profile</a></div>
    </Panel>
    <Panel className="scout-findings"><SectionHeader title="Tactical observations" description="Deterministic findings across the selected sample." />
      {!s.findings.length && <StateMessage kind="empty" title="No recurring findings">At least two eligible matches are required.</StateMessage>}
      {s.findings.map(f => <article className="scout-finding" key={f.rule_id}><h3>{f.title}</h3>
        <p>{f.kind} · {f.matching_matches} / {f.sample_size} eligible · {f.coverage.selected} selected</p>
        <p>{f.methodology}</p><ul>{f.evidence.map(e => <li key={e.match_id}>
          <a href={'#match/'+e.match_id}>Match {e.match_id}</a> · {metricLabel(e.metric).replace(/:\s*/g, ': ')} {metricText(e.value,2)}
          {' · '}{e.matches_rule ? 'Meets rule' : 'Outside rule'}</li>)}</ul></article>)}
      <details><summary>Source-match observations and optional AI explanations</summary>
        {report.match_observations.map(i => <article className="scout-finding" key={i.insight_id}>
          <Badge tone="cyan">{i.category} · single match</Badge><h3>{i.title}</h3><p>{i.explanation}</p>
          <a href={'#match/'+i.match_id}>Match {i.match_id}</a>
          <ul>{i.evidence.map((e,n) => <li key={n}>{metricLabel(e.metric).replace(/:\s*/g, ': ')} · {metricText(e.value,2)} {e.unit}</li>)}</ul>
          <p className="scout-note">Sample {i.sample_size} {i.sample_unit} · {i.coverage_complete ? 'Rule inputs available' : 'Incomplete rule inputs'}</p>
          <AIExplanation matchId={i.match_id} insightId={i.insight_id} />
        </article>)}
      </details>
    </Panel>
    {groups.map(([title,keys]) => <Panel key={title}><SectionHeader title={title+' analysis'} />
      <DataTable caption={title+' aggregate'} headings={['Metric','Total','Per match','Eligible']}
        rows={keys.map(k => { const m=s.metrics[k]; return [metricLabel(k),metricText(m?.total,2),
          metricText(m?.per_match,2),m ? m.eligible_matches+' / '+m.selected_matches : 'Unavailable'] })} />
      {title === 'Attacking' && <p>Shot conversion · {metricText(report.preparation.shot_conversion_pct,1)}
        {report.preparation.shot_conversion_pct != null ? '%' : ''} of eligible shots</p>}
      {title === 'Passing' && <p>Classified pass completion · {metricText(s.derived.pass_completion_pct,1)}
        {s.derived.pass_completion_pct != null ? '%' : ''}. Progressive totals require complete classification.</p>}
      <details><summary>Match-level {title.toLowerCase()} metrics</summary>
        <DataTable caption={title+' by match'} headings={['Match',...keys.map(metricLabel)]}
          rows={s.matches.map(m => [<a href={'#match/'+m.match_id}>{m.date || m.match_id} · {m.side}</a>,
            ...keys.map(k => metricText(m.metrics[k],2))])} /></details>
    </Panel>)}
    <Panel><SectionHeader title="Home and away comparison" />
      <DataTable caption="Venue comparison" headings={['Venue','Matches','Shots / match','xG / match']}
        rows={(['home','away'] as const).map(side => {
          const rows=s.matches.filter(m => m.side===side)
          const avg=(key:string) => rows.length && rows.every(r => r.metrics[key] != null)
            ? rows.reduce((a,r) => a + r.metrics[key]!,0)/rows.length : null
          return [side,String(rows.length),metricText(avg('shots'),2),metricText(avg('xg'),2)]
        })} />
    </Panel>
    <section className="scout-section"><h2>Event distributions</h2>
      <p className="scout-note">Locations describe recorded actions. They do not establish formations or intent.</p>
      <Fingerprints report={s} /></section>
    <section className="scout-section"><h2>Match trends</h2><MatchTrend report={s} /></section>
    <Panel><SectionHeader title="Key contributors" description="Recorded contribution thresholds, listed alphabetically." />
      {!report.contributors.length && <StateMessage kind="empty" title="No qualifying contributors">No player meets the thresholds with reconciled source records. Legacy sources remain unverified.</StateMessage>}
      <div className="opposition-player-grid">{report.contributors.map(p => <article className="player-card" key={p.player_id}>
        <strong>{p.name || 'Player '+p.player_id}</strong><span>{p.participation.confirmed_appearances} confirmed appearances</span>
        <p>{p.reasons.join(' · ')}</p>
        <span>Goals {metricText(p.metrics.goals?.total,0)} · Key passes {metricText(p.metrics.key_passes?.total,0)}</span>
        <span>Tackles {metricText(p.metrics.tackles?.total,0)} · Interceptions {metricText(p.metrics.interceptions?.total,0)}</span>
        <a href={'#player-scouting/'+p.player_id+'?team='+report.team_id+'&matches='+p.match_ids.join(',')}>Open player scouting</a>
        <div>{p.match_ids.map(mid => <a key={mid} href={'#match/'+mid}>Match {mid} </a>)}</div>
      </article>)}</div>
    </Panel>
    <Panel><SectionHeader title="Data limitations" />{report.limitations.map(l => <p className="scout-note" key={l}>{l}</p>)}</Panel>
  </div>
}

export function OppositionAnalysis() {
  const [initial] = useState(() => readOpposition(window.location.hash))
  const [scope,setScope] = useState<Scope>(initial.scope)
  const [selected,setSelected] = useState<number[]|null>(initial.matches)
  const [submitted,setSubmitted] = useState<string|null>(() => initial.run && initial.matches ? oppositionPath(initial.scope,initial.matches) : null)
  const [briefPath,setBriefPath] = useState<string|null>(null)
  const [briefGeneration,setBriefGeneration] = useState(0)
  useEffect(() => {
    function update() {
      if (!window.location.hash.startsWith('#opposition')) return
      const n=readOpposition(window.location.hash)
      setScope(n.scope); setSelected(n.matches); setSubmitted(n.run && n.matches ? oppositionPath(n.scope,n.matches) : null)
      setBriefPath(null)
    }
    window.addEventListener('hashchange',update)
    return () => window.removeEventListener('hashchange',update)
  }, [])
  const teams=useResource<Page<TeamDirectoryItem>>('/teams?limit=200')
  const comps=useResource<Page<Competition>>(paths.competitions())
  const seasons=useResource<Page<Season>>(scope.competition ? paths.seasons(Number(scope.competition)) : null)
  const catalog=useResource<Page<ScopeMatch> & { selection_limit:number }>(catalogPath(scope))
  const result=useResource<OppositionReport>(submitted)
  function change(patch:Partial<Scope>) {
    setScope(s => ({...s,...patch})); setSelected(null); setSubmitted(null); setBriefPath(null)
  }
  const selectionLimit = catalog.status === 'success' ? catalog.data.selection_limit : 200
  const available=catalog.status === 'success' ? catalog.data.items : []
  const ids=selected ?? (catalog.status === 'success' && catalog.data.total <= selectionLimit && catalog.data.total === available.length ? available.map(m => m.match_id) : [])
  function toggle(id:number) { setSelected(ids.includes(id) ? ids.filter(i => i !== id) : [...ids,id]); setSubmitted(null); setBriefPath(null) }
  function run() {
    if (!ids.length || ids.length>selectionLimit) return
    const path=oppositionPath(scope,ids)
    if (path === submitted) result.retry()
    setSubmitted(path); setBriefPath(null)
    window.history.replaceState(null,'',oppositionHash(scope,ids))
  }
  return <>
    <PageHeader eyebrow="Analysis / Match preparation" title="Opposition Analysis"
      description="Review historical opponent performances and prepare an evidence-backed brief." />
    {submitted && <DataFreshness status={result.status} fetchedAt={result.fetchedAt} onRefresh={result.refresh} />}
    <Panel className="scout-controls opposition-workspace-controls">
      <div className="scout-filters">
        <SelectField label="Opponent team" value={scope.team} disabled={teams.status !== 'success'}
          onChange={team => change({...emptyScope,team})} options={[{value:'',label:'Select opponent'},
            ...(teams.status === 'success' ? teams.data.items.map(t => ({value:String(t.team_id),label:t.name || String(t.team_id)})) : [])]} />
        <SelectField label="Competition" value={scope.competition} disabled={comps.status !== 'success'}
          onChange={competition => change({competition,season:''})} options={[{value:'',label:'All competitions'},
            ...(comps.status === 'success' ? comps.data.items.map(c => ({value:String(c.competition_id),label:c.name || String(c.competition_id)})) : [])]} />
        <SelectField label="Season" value={scope.season} disabled={!scope.competition || seasons.status !== 'success'}
          onChange={season => change({season})} options={[{value:'',label:'All seasons'},
            ...(seasons.status === 'success' ? seasons.data.items.map(s => ({value:String(s.season_id),label:s.name || String(s.season_id)})) : [])]} />
        <SelectField label="Venue" value={scope.side} onChange={side => change({side})}
          options={[{value:'',label:'All venues'},{value:'home',label:'Home'},{value:'away',label:'Away'}]} />
      </div>
      {[teams,comps,...(scope.competition ? [seasons] : []),...(scope.team ? [catalog] : [])].map((r,i) =>
        r.status === 'error' && <RequestState key={i} status="error" message={r.message} retry={r.retry} />)}
      {scope.team && catalog.status === 'loading' && <RequestState status="loading" retry={catalog.retry} />}
      {scope.team && catalog.status === 'success' && <fieldset><legend>{ids.length} selected · {catalog.data.total} available</legend>
        {!available.length && <p>No historical matches in this scope.</p>}
        {catalog.data.total > available.length && <p className="coverage-warning">Showing the first 200 matches. Narrow the scope to access others.</p>}
        {catalog.data.total > selectionLimit && <p className="coverage-warning">Select up to {selectionLimit} matches. Narrow the scope if needed.</p>}
        <div className="scout-actions"><Button disabled={catalog.data.total>selectionLimit || catalog.data.total > available.length} onClick={() => {
          setSelected(available.map(m => m.match_id)); setSubmitted(null); setBriefPath(null) }}>Select all</Button>
          <Button onClick={() => { setSelected([]); setSubmitted(null); setBriefPath(null) }}>Clear selection</Button></div>
        <div className="scout-matches">{available.map(m => <label key={m.match_id}><input type="checkbox"
          checked={ids.includes(m.match_id)} disabled={!ids.includes(m.match_id) && ids.length>=selectionLimit}
          onChange={() => toggle(m.match_id)} />{m.date || m.match_id} · vs {m.opponent_name || m.opponent_id} · {m.side} · {m.season_name || m.season_id}</label>)}</div>
      </fieldset>}
      <div className="scout-actions"><Button variant="primary" disabled={!ids.length} onClick={run}>Analyze opposition</Button></div>
    </Panel>
    {!scope.team && <Panel><StateMessage kind="empty" title="Choose an opponent">Select a team to inspect its imported history.</StateMessage></Panel>}
    {submitted && result.status === 'loading' && <RequestState status="loading" retry={result.retry} />}
    {submitted && result.status === 'error' && <RequestState status="error" message={result.message} retry={result.retry} />}
    {submitted && result.status === 'success' && <>
      <Analysis report={result.data} scope={scope} />
      <Panel className="opposition-actions"><SectionHeader title="Match preparation brief" description="Generate a structured report for this selection." />
        <Button variant="primary" onClick={() => { const p=oppositionPath(scope,ids,true)
          setBriefPath(p); setBriefGeneration(g => g+1) }}>Generate preparation brief</Button>
      </Panel>
    </>}
    <PreparationDocument key={briefGeneration} path={briefPath} />
  </>
}
