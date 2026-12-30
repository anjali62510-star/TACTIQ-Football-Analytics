import { useResource } from '../../api/useResource'
import { Panel, SectionHeader, StatCard } from '../../components/ui'
import type { Match } from '../../api/client'
import type { Overview } from '../competition/types'
import type { InsightPage } from '../insights/types'
import { matchSection, scopedHash } from './state'
import type { WorkspaceScope } from './state'

export function overviewResourcePaths(matches: Match[], scope: WorkspaceScope) {
  const latest = matches[0]
  const competition = scope.competition ?? latest?.competition_id
  const season = scope.season ?? (scope.competition ? null : latest?.season_id)
  return [competition ? '/competition-intelligence/' + competition + (season ? '?season_id=' + season : '') : null,
    latest ? '/matches/' + latest.match_id + '/insights?limit=1' : null]
}

export function OverviewAnalytics({ matches, scope }: { matches: Match[]; scope: WorkspaceScope }) {
  const latest = matches[0]
  const competition = scope.competition ?? latest?.competition_id
  const season = scope.season ?? (scope.competition ? null : latest?.season_id)
  const params = season ? '?season_id=' + season : ''
  const overview = useResource<Overview>(competition ? '/competition-intelligence/' + competition + params : null)
  const insights = useResource<InsightPage>(latest ? '/matches/' + latest.match_id + '/insights?limit=1' : null)
  const loadedAt = overview.fetchedAt ? new Date(overview.fetchedAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : null
  const scored = matches.filter(m => m.home_score != null && m.away_score != null)
  const max = Math.max(1, ...scored.map(m => (m.home_score ?? 0) + (m.away_score ?? 0)))
  const insight = insights.status === 'success' ? insights.data.items[0] : null
  return <div className="overview-trends">
    <Panel><SectionHeader eyebrow="Competition sample" title={overview.status === 'success' ? overview.data.competition_name || 'Competition' : 'Competition overview'}
      description={scope.competition ? 'Source-backed totals for the selected competition scope.' : 'Totals for the latest match’s competition and season.'} />
      {overview.status === 'success' ? <div className="overview-metric-grid">{[
        ['Goals', overview.data.metrics.goals_scored?.total], ['Shots', overview.data.metrics.shots?.total], ['xG', overview.data.metrics.xg?.total],
      ].map(([label, value]) => <StatCard key={String(label)} label={String(label)} value={value == null ? 'Unavailable' : String(Number(Number(value).toFixed(2)))} note="Selected sample" />)}</div> :
        <p className="muted" role="status">{overview.status === 'error' ? 'Competition data could not be loaded.' : competition ? 'Loading competition data…' : 'No competition available.'}</p>}
      {overview.status === 'error' && <button className="button" onClick={overview.retry}>Retry</button>}
      {overview.status === 'success' && <><p className="muted">Last fetched {loadedAt || 'just now'} · Historical StatsBomb data</p>
        <a href={scopedHash('competition-intelligence', { competition: competition || null, season: season || null })}>Open competition intelligence</a></>}
    </Panel>
    <Panel><SectionHeader eyebrow="Rule-based observation" title="Latest match insight" description="Evidence-backed interpretation of recorded events." />
      {insight && latest ? <><h3>{insight.title}</h3><p className="muted">{insight.explanation}</p>
        <a href={matchSection(latest.match_id, 'insights')}>Inspect match evidence</a></> :
        <p className="muted" role="status">{insights.status === 'error' ? 'Insights could not be loaded.' : !latest ? 'No match available.' : insights.status === 'success' ? 'No qualifying observation in this match.' : 'Loading insights…'}</p>}
      {insights.status === 'error' && <button className="button" onClick={insights.retry}>Retry</button>}
    </Panel>
    <Panel><SectionHeader eyebrow="Recent matches" title="Goals by match" description="Combined recorded scores for the recent match archive below." />
      {scored.length ? scored.map(m => {
        const goals = (m.home_score ?? 0) + (m.away_score ?? 0)
        return <a className="trend-bar" href={'#match/' + m.match_id} key={m.match_id}>
          <span>{m.home_team_name} · {m.away_team_name}</span><span className="trend-track"><i style={{ width: 100 * goals / max + '%' }} /></span><strong>{goals}</strong>
        </a>
      }) : <p className="muted">Recorded scores are unavailable.</p>}
    </Panel>
  </div>
}
