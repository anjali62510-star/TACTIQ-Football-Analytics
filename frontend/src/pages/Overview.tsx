import { queryPath } from '../api/client'
import { useResource } from '../api/useResource'
import { RequestState } from '../components/RequestState'
import { Icon } from '../components/Icon'
import type { IconName } from '../components/Icon'
import { PitchReference } from '../components/PitchReference'
import { Panel, SectionHeader, SelectField, StateMessage, StatCard } from '../components/ui'
import { readWorkspace, scopedHash, workspaceHash } from '../features/workspace/state'
import type { Dashboard } from '../features/workspace/types'
import { OverviewAnalytics } from '../features/workspace/OverviewAnalytics'
import { matchDate } from './MatchExplorer'
import '../features/workspace/workspace.css'
import '../styles/overview.css'

const workspaces: { label:string; route:string; description:string; icon:IconName; scoped?:boolean }[] = [
  { label:'Competition Intelligence', route:'competition-intelligence', description:'Explore competition samples and trends.', icon:'layers', scoped:true },
  { label:'Match Explorer', route:'matches', description:'Find matches and open the analysis tools.', icon:'match' },
  { label:'Team Profiles', route:'teams', description:'Review team performance and match history.', icon:'team' },
  { label:'Player Scouting', route:'player-scouting', description:'Inspect player evidence across matches.', icon:'player', scoped:true },
  { label:'Team Scouting', route:'scouting', description:'Review recurring patterns in the sample.', icon:'lab', scoped:true },
  { label:'Opposition Analysis', route:'opposition', description:'Prepare an evidence-backed opposition brief.', icon:'compare', scoped:true },
  { label:'Intelligence Brief', route:'brief', description:'Build and export a match report.', icon:'brief' },
]

export function Overview() {
  const scope=readWorkspace(window.location.hash)
  const result=useResource<Dashboard>(queryPath('/workspace/dashboard',{
    competition_id:scope.competition || undefined,season_id:scope.season || undefined}))
  function change(competition:number|null,season:number|null) { window.location.hash=workspaceHash({competition,season}) }
  return <div className="workspace-overview">
    <header className="overview-hero">
      <div className="overview-hero-copy">
        <div className="eyebrow"><span className="eyebrow-line" />Executive workspace</div>
        <h1>Football intelligence</h1>
        <p>Explore match evidence, compare performance and prepare tactical insights.</p>
        <div className="hero-actions">
          <a className="button button--primary" href="#matches">Explore matches <Icon name="arrow" /></a>
          <a className="button button--secondary" href={scopedHash('competition-intelligence',scope)}>Competition intelligence</a>
        </div>
      </div>
      <div className="overview-hero-art" aria-hidden="true"><PitchReference />
        <span className="pitch-caption"><i /> Pitch reference · 120 × 80</span></div>
    </header>
    {result.status==='loading' && <Panel><RequestState status="loading" retry={result.retry} /></Panel>}
    {result.status==='error' && <Panel><RequestState status="error" message={result.message} retry={result.retry} />
      {scope.competition && <a href="#overview">Clear scope</a>}</Panel>}
    {result.status==='success' && <>
      <section className="overview-archive" aria-label="Imported archive">
        <div className="overview-section-title"><div><div className="eyebrow">Source coverage</div><h2>Imported archive</h2></div>
          <span className="archive-note">Imported matches only</span></div>
        <div className="workspace-cards">{[
          ['Matches',result.data.counts.matches,'Imported matches'],
          ['Teams',result.data.counts.teams,'In selected matches'],
          ['Players',result.data.counts.players,'Listed in selected matches'],
          ['Event coverage',result.data.counts.matches_with_events+' / '+result.data.counts.matches,'Matches with events'],
          ['Provenance',result.data.counts.matches_with_provenance+' / '+result.data.counts.matches,'Matches with ingestion records'],
        ].map(([label,value,note])=><StatCard key={label} label={String(label)} value={String(value)} note={String(note)} />)}</div>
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
      </section>
      <section className="overview-recent">
        <div className="overview-section-title"><div><div className="eyebrow">Match archive</div><h2>Recent imported matches</h2></div>
          <a href="#matches" className="text-action">Match Explorer <Icon name="arrow" /></a></div>
        {!result.data.recent_matches.length?<StateMessage kind="empty" title="No imported matches">Change the scope or import source data.</StateMessage>:
          <div className="workspace-match-list">{result.data.recent_matches.map(m=><a key={m.match_id} href={'#match/'+m.match_id}>
            <span className="match-card-kicker"><Icon name="match" /> {m.competition_name || 'Competition '+m.competition_id} · {m.season_name || m.season_id}</span>
            <strong>{m.home_team_name || m.home_team_id} <b>{m.home_score ?? '—'} : {m.away_score ?? '—'}</b> {m.away_team_name || m.away_team_id}</strong>
            <span className="match-card-bottom">{matchDate(m.date)} <Icon name="arrow" /></span></a>)}</div>}
      </section>
      <OverviewAnalytics matches={result.data.recent_matches} scope={scope} />
      <Panel className="overview-reliability"><SectionHeader title="Data reliability" description="Latest validation run across the quality workspace." />
        {result.data.quality?<p>{result.data.quality.match_ids.length} matches validated ·
          {' '+result.data.quality.severity_counts.critical+' critical, '+result.data.quality.severity_counts.warning+' warnings, '+
           result.data.quality.severity_counts.informational+' informational groups'} · {result.data.quality.generated_at}</p>:
          <p>Validation has not been recorded.</p>}
        <a className="text-action" href="#data-quality">Open Data Quality <Icon name="arrow" /></a>
      </Panel>
    </>}
    <section className="overview-workspaces"><div className="overview-section-title"><div>
      <div className="eyebrow">Analysis tools</div><h2>Analysis workspaces</h2></div></div>
      <div className="workspace-cards">{workspaces.map(w=><a className="workspace-tile" key={w.route}
        href={w.scoped?scopedHash(w.route,scope):'#'+w.route}>
        <span className="tile-icon"><Icon name={w.icon} /></span><strong>{w.label}</strong>
        <span>{w.description}</span><Icon name="arrow" /></a>)}</div>
    </section>
  </div>
}
