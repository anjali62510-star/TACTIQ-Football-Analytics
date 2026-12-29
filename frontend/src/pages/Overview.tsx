import { queryPath } from '../api/client'
import { useResource } from '../api/useResource'
import { RequestState } from '../components/RequestState'
import { PageHeader, Panel, SectionHeader, SelectField, StateMessage, StatCard } from '../components/ui'
import { readWorkspace, scopedHash, workspaceHash } from '../features/workspace/state'
import type { Dashboard } from '../features/workspace/types'
import { matchDate } from './MatchExplorer'
import '../features/workspace/workspace.css'

export function Overview() {
  const scope=readWorkspace(window.location.hash)
  const result=useResource<Dashboard>(queryPath('/workspace/dashboard',{
    competition_id:scope.competition || undefined,season_id:scope.season || undefined}))
  function change(competition:number|null,season:number|null) { window.location.hash=workspaceHash({competition,season}) }
  return <div className="workspace-overview">
    <PageHeader eyebrow="TACTIQ / Executive workspace" title="Football intelligence"
      description="Explore imported match evidence and move into the analysis workspaces." />
    {result.status==='loading' && <Panel><RequestState status="loading" retry={result.retry} /></Panel>}
    {result.status==='error' && <Panel><RequestState status="error" message={result.message} retry={result.retry} />
      {scope.competition && <a href="#overview">Clear scope</a>}</Panel>}
    {result.status==='success' && <>
      <Panel><SectionHeader eyebrow="Analysis scope" title="Imported archive" description={result.data.coverage_note} />
        <div className="workspace-filters">
          <SelectField label="Dashboard competition" value={scope.competition?String(scope.competition):''}
            onChange={v=>change(v?Number(v):null,null)} options={[{value:'',label:'All competitions'},
              ...[...new Map(result.data.catalog.map(c=>[c.competition_id,c])).values()].map(c=>({
                value:String(c.competition_id),label:c.name || 'Competition '+c.competition_id}))]} />
          <SelectField label="Dashboard season" value={scope.season?String(scope.season):''} disabled={!scope.competition}
            onChange={v=>change(scope.competition,v?Number(v):null)} options={[{value:'',label:'All seasons'},
              ...result.data.catalog.filter(c=>c.competition_id===scope.competition).map(c=>({
                value:String(c.season_id),label:c.season_name || 'Season '+c.season_id}))]} />
        </div>
        <div className="workspace-cards">{[
          ['Matches',result.data.counts.matches,'Imported matches'],
          ['Teams',result.data.counts.teams,'In selected matches'],
          ['Players',result.data.counts.players,'Listed in selected matches'],
          ['Event coverage',result.data.counts.matches_with_events+' / '+result.data.counts.matches,'Matches with events'],
          ['Provenance',result.data.counts.matches_with_provenance+' / '+result.data.counts.matches,'Matches with ingestion records'],
        ].map(([label,value,note])=><StatCard key={label} label={String(label)} value={String(value)} note={String(note)} />)}</div>
      </Panel>
      <Panel><SectionHeader title="Recent imported matches" description="Ordered by recorded match date." />
        {!result.data.recent_matches.length?<StateMessage kind="empty" title="No imported matches">Change the scope or import source data.</StateMessage>:
          <div className="workspace-match-list">{result.data.recent_matches.map(m=><a key={m.match_id} href={'#match/'+m.match_id}>
            <span>{m.competition_name || 'Competition '+m.competition_id} · {m.season_name || m.season_id}</span>
            <strong>{m.home_team_name || m.home_team_id} vs {m.away_team_name || m.away_team_id}</strong>
            <span>{matchDate(m.date)} · {m.home_score ?? '—'} : {m.away_score ?? '—'}</span></a>)}</div>}
      </Panel>
      <Panel><SectionHeader title="Data reliability" description="Latest recorded validation run across the quality workspace." />
        {result.data.quality?<p>{result.data.quality.match_ids.length} matches validated ·
          {' '+result.data.quality.severity_counts.critical+' critical, '+result.data.quality.severity_counts.warning+' warnings, '+
           result.data.quality.severity_counts.informational+' informational groups'} · {result.data.quality.generated_at}</p>:
          <p>Validation has not been recorded.</p>}
        <a href="#data-quality">Open Data Quality</a>
      </Panel>
    </>}
    <Panel><SectionHeader title="Analysis workspaces" description="Each workspace controls its own analysis scope." />
      <div className="workspace-cards">{[
        ['Competition Intelligence',scopedHash('competition-intelligence',scope),'Explore competition samples'],
        ['Match Explorer','#matches','Find imported matches'],
        ['Team Profiles','#teams','Inspect team performance'],
        ['Player Scouting',scopedHash('player-scouting',scope),'Compare player appearances'],
        ['Team Scouting',scopedHash('scouting',scope),'Select a team and matches'],
        ['Opposition Analysis',scopedHash('opposition',scope),'Prepare an opposition report'],
        ['Intelligence Brief','#brief','Generate a match report'],
      ].map(([label,href,desc])=><a className="workspace-tile" key={label} href={href}><strong>{label}</strong><span>{desc}</span></a>)}</div>
    </Panel>
  </div>
}
