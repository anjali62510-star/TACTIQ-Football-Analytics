import { useEffect, useState } from 'react'
import { paths } from '../api/client'
import type { Competition, Page, Season } from '../api/client'
import { useResource } from '../api/useResource'
import { DataFreshness } from '../components/DataFreshness'
import { RequestState } from '../components/RequestState'
import { Button, DataTable, PageHeader, Panel, SectionHeader, SelectField, StateMessage, StatCard } from '../components/ui'
import type { TeamDirectoryItem } from '../features/teams/types'
import { analysisPath, catalogPath, metricLabel, metricText, readScouting, scoutingHash } from '../features/scouting/state'
import { Fingerprints, MatchTrend } from '../features/scouting/ScoutingCharts'
import type { Scope, ScopeMatch, ScoutingReport } from '../features/scouting/types'
import { SampleDetails } from '../features/comparison/SampleDetails'
import '../features/scouting/scouting.css'

const groups = [
  ['Attacking',['goals_scored','shots','shots_on_target','xg','non_penalty_xg','shot_goals']],
  ['Passing',['passes_attempted','completed_passes','progressive_passes','progressive_evaluable','progressive_unknown','key_passes','through_balls','crosses']],
  ['Defensive',['tackles','interceptions','recoveries','clearances','blocks','fouls_committed','yellow_cards','red_cards']],
] as const

function Report({ report }: { report:ScoutingReport }) {
  return <div className="scout-result">
    <Panel className="scout-coverage"><SectionHeader eyebrow="Selected evidence" title={report.team_name || 'Team '+report.team_id}
      description={report.selected_matches + ' selected matches · ' + report.excluded_count + ' excluded'} />
      <a href={'#team/'+report.team_id}>Open team profile</a>
      <a href={window.location.hash.replace(/^#scouting/,'#opposition')}>Open opposition analysis</a>
      <p className="scout-note">{report.competitions.map(c => 'Competition '+c.competition_id+' / season '+c.season_id+' · '+c.matches+' matches').join(' | ') || 'No selected competition scope.'}</p>
      <SampleDetails context={report.sample_context} />
      {report.warnings.map(w => <p className="coverage-warning" key={w}>{w}</p>)}
      {!!report.excluded_count && <details><summary>Excluded matches</summary><ul>{report.exclusions.map(e =>
        <li key={e.match_id}><a href={'#match/'+e.match_id}>Match {e.match_id}</a> · {e.reason}</li>)}</ul>
        {report.excluded_count > report.exclusions.length && <p>First {report.exclusions.length} exclusions shown.</p>}</details>}
    </Panel>
    {!report.selected_matches ? <Panel><StateMessage kind="empty" title="No eligible matches">Adjust the scope.</StateMessage></Panel> : <>
      <section className="scout-section scout-findings"><h2>Recurring findings</h2>
        {!report.findings.length && <Panel><StateMessage kind="empty" title="No recurring findings">
          At least two eligible matches and the configured thresholds are required.</StateMessage></Panel>}
        {report.findings.map(f => <article className="scout-finding" key={f.rule_id}>
          <h3>{f.title}</h3><p>Descriptive observation · {f.matching_matches} / {f.sample_size} eligible matches · {f.coverage.selected} selected</p>
          <p>{f.methodology}</p><ul>{f.evidence.map(e => <li key={e.match_id}>
            <a href={'#match/'+e.match_id}>Match {e.match_id}</a> · {metricLabel(e.metric).replace(/:\s*/g, ': ')}: {metricText(e.value,2)}
            {' · '}{f.kind === 'variation' ? 'Contributes to range' : e.matches_rule ? 'Meets rule' : 'Does not meet rule'}
            {(e.source_revision || e.snapshot_fingerprint || e.event_ids.length > 0) && <details className="scout-source-details">
              <summary>Source identifiers</summary>
              {e.source_revision && <p>Revision · {e.source_revision}</p>}
              {e.snapshot_fingerprint && <p>Snapshot · {e.snapshot_fingerprint}</p>}
              {e.event_ids.length > 0 && <p>Events · {e.event_ids.join(', ')}</p>}
            </details>}
          </li>)}</ul></article>)}
      </section>
      <section className="scout-section"><h2>Aggregate performance</h2>
        <div className="scout-cards">{Object.entries(report.derived).map(([key,value]) => <StatCard key={key}
          label={metricLabel(key)} value={metricText(value,2)+(key === 'pass_completion_pct' && value != null ? '%' : '')}
          note="Pooled selected matches" />)}</div>
        {groups.map(([title,keys]) => <Panel key={title}><SectionHeader title={title+' metrics'} />
          <DataTable caption={title+' aggregate metrics'} headings={['Metric','Total','Per match','Eligible']}
            rows={keys.map(key => { const m = report.metrics[key]; return [metricLabel(key),metricText(m?.total,2),
              metricText(m?.per_match,2),m ? m.eligible_matches+' / '+m.selected_matches : 'Unavailable'] })} />
        </Panel>)}
      </section>
      <section className="scout-section"><h2>Tactical fingerprint</h2>
        <p className="scout-note">Event locations use the 120 × 80 attacking grid. Counts describe recorded actions.
          Identified progression may be incomplete. It is not a complete progressive-pass total.</p>
        <Fingerprints report={report} /></section>
      <section className="scout-section"><h2>Match-to-match trends</h2><MatchTrend report={report} /></section>
      <Panel className="scout-section"><SectionHeader title="Selected match evidence" />
        <DataTable caption="Selected match evidence" headings={['Match','Scope','Venue','Source']}
          rows={report.matches.map(r => [<a href={'#match/'+r.match_id}>vs {r.opponent_name || r.opponent_id} · {r.date || r.match_id}</a>,
            (r.competition_name || r.competition_id)+' / '+(r.season_name || r.season_id),r.side,
            r.source_revision ? <span title={r.snapshot_fingerprint || ''}>{r.source_revision.slice(0,12)}</span> : 'Unavailable'])} />
        {report.matches.flatMap(r => r.warnings.map(w => <p className="scout-note" key={r.match_id+':'+w}>Match {r.match_id} · {w}</p>))}
      </Panel>
    </>}
  </div>
}

export function ScoutingIntelligence() {
  const [initial] = useState(() => readScouting(window.location.hash))
  const [scope,setScope] = useState<Scope>(initial.scope)
  const [selected,setSelected] = useState<number[]|null>(initial.matches)
  const [submitted,setSubmitted] = useState<string|null>(() => initial.run ? analysisPath(initial.scope,initial.matches) : null)
  useEffect(() => {
    const update = () => {
      if (!window.location.hash.startsWith('#scouting')) return
      const next = readScouting(window.location.hash)
      setScope(next.scope); setSelected(next.matches)
      setSubmitted(next.run ? analysisPath(next.scope,next.matches) : null)
    }
    window.addEventListener('hashchange',update)
    return () => window.removeEventListener('hashchange',update)
  }, [])
  const teams = useResource<Page<TeamDirectoryItem>>('/teams?limit=200')
  const competitions = useResource<Page<Competition>>(paths.competitions())
  const seasons = useResource<Page<Season>>(scope.competition ? paths.seasons(Number(scope.competition)) : null)
  const catalog = useResource<Page<ScopeMatch> & { selection_limit:number }>(catalogPath(scope))
  const report = useResource<ScoutingReport>(submitted)
  function change(patch:Partial<Scope>) {
    setScope(s => ({ ...s, ...patch })); setSelected(null); setSubmitted(null)
  }
  const selectionLimit = catalog.status === 'success' ? catalog.data.selection_limit : 200
  const available = catalog.status === 'success' ? catalog.data.items : []
  const ids = selected ?? (catalog.status === 'success' && catalog.data.total <= selectionLimit && catalog.data.total === available.length ? available.map(r => r.match_id) : [])
  function toggle(id:number) {
    setSelected(ids.includes(id) ? ids.filter(v => v !== id) : [...ids,id])
    setSubmitted(null)
  }
  function run() {
    if (!ids.length || ids.length > selectionLimit) return
    const path = analysisPath(scope,ids)
    const hash = scoutingHash(scope,ids)
    if (submitted === path) report.retry()
    setSubmitted(path)
    if (window.location.hash !== hash) window.location.hash = hash
  }
  return <>
    <PageHeader eyebrow="Analysis / Cross-match workspace" title="Scouting Intelligence"
      description="Inspect recurring event-based patterns across selected real matches." />
    {submitted && <DataFreshness status={report.status} fetchedAt={report.fetchedAt} onRefresh={report.refresh} />}
    <Panel className="scout-controls">
      <div className="scout-filters">
        <SelectField label="Scouting team" value={scope.team} disabled={teams.status !== 'success'}
          onChange={team => change({ team, competition:'', season:'', side:'' })} options={[
            {value:'',label:'Select a team'}, ...(teams.status === 'success' ? teams.data.items.map(t => ({
              value:String(t.team_id),label:t.name || 'Team '+t.team_id })) : [])]} />
        <SelectField label="Competition" value={scope.competition} disabled={competitions.status !== 'success'}
          onChange={competition => change({ competition, season:'' })} options={[{value:'',label:'All competitions'},
            ...(competitions.status === 'success' ? competitions.data.items.map(c => ({value:String(c.competition_id),label:c.name || String(c.competition_id)})) : [])]} />
        <SelectField label="Season" value={scope.season} disabled={!scope.competition || seasons.status !== 'success'}
          onChange={season => change({ season })} options={[{value:'',label:'All seasons'},
            ...(seasons.status === 'success' ? seasons.data.items.map(s => ({value:String(s.season_id),label:s.name || String(s.season_id)})) : [])]} />
        <SelectField label="Venue" value={scope.side} onChange={side => change({ side })}
          options={[{value:'',label:'All venues'},{value:'home',label:'Home'},{value:'away',label:'Away'}]} />
      </div>
      {[teams,competitions,...(scope.competition ? [seasons] : []),...(scope.team ? [catalog] : [])].map((r,i) =>
        r.status === 'error' && <RequestState key={i} status="error" message={r.message} retry={r.retry} />)}
      {scope.team && catalog.status === 'loading' && <RequestState status="loading" retry={catalog.retry} />}
      {catalog.status === 'success' && scope.team && <fieldset><legend>Eligible matches · {ids.length} selected</legend>
        {!available.length && <p>No matches in this scope.</p>}
        {catalog.data.total > available.length && <p className="coverage-warning">Showing the first 200 matches. Narrow the scope to access others.</p>}
        {catalog.data.total > selectionLimit && <p className="coverage-warning">Select up to {selectionLimit} matches or narrow the scope.</p>}
        <div className="scout-actions"><Button disabled={catalog.data.total > selectionLimit || catalog.data.total > available.length} onClick={() => { setSelected(available.map(r => r.match_id)); setSubmitted(null) }}>Select all</Button>
          <Button onClick={() => { setSelected([]); setSubmitted(null) }}>Clear selection</Button></div>
        <div className="scout-matches">{available.map(r => <label key={r.match_id}><input type="checkbox"
          checked={ids.includes(r.match_id)} disabled={!ids.includes(r.match_id) && ids.length >= selectionLimit}
          onChange={() => toggle(r.match_id)} />{r.date || r.match_id} · vs {r.opponent_name || r.opponent_id} · {r.side} · {r.competition_name || r.competition_id} / {r.season_name || r.season_id}</label>)}</div>
      </fieldset>}
      <div className="scout-actions"><Button variant="primary" disabled={!ids.length || ids.length > selectionLimit} onClick={run}>
        {submitted ? 'Refresh analysis' : 'Analyze matches'}</Button></div>
    </Panel>
    {!scope.team && <Panel><StateMessage kind="empty" title="Choose a team">Select a team to inspect its imported matches.</StateMessage></Panel>}
    {submitted && report.status === 'loading' && <Panel><RequestState status="loading" retry={report.retry} /></Panel>}
    {submitted && report.status === 'error' && <Panel><RequestState status="error" message={report.message} retry={report.retry} /></Panel>}
    {submitted && report.status === 'success' && report.data.team_id === Number(scope.team) && <Report report={report.data} />}
  </>
}
