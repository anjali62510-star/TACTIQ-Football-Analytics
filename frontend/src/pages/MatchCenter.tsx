import { useEffect, useRef, useState } from 'react'
import { profileHash, briefHash, scopedHash } from '../features/workspace/state'
import { TacticalInsights } from '../features/insights/TacticalInsights'
import { MatchTimeline } from '../features/timeline/MatchTimeline'
import { PassingNetwork } from '../features/passing/PassingNetwork'
import { ShotAnalysis } from '../features/shots/ShotAnalysis'
import { paths } from '../api/client'
import type { Match, MatchMetrics, TeamMetrics } from '../api/client'
import { refreshResourceScope, useResource } from '../api/useResource'
import { DataFreshness } from '../components/DataFreshness'
import { RequestState } from '../components/RequestState'
import { Icon } from '../components/Icon'
import { EntityMark } from '../components/EntityMark'
import { Badge, PageHeader, Panel, SectionHeader, StateMessage } from '../components/ui'
import { matchDate, score, teamName } from './MatchExplorer'

type MetricKey = 'goals_scored' | 'shots' | 'shots_on_target' | 'xg' | 'non_penalty_xg' |
  'passes_attempted' | 'completed_passes' | 'pass_completion_pct'
const metrics: { key: MetricKey; label: string; digits?: number; suffix?: string }[] = [
  { key: 'goals_scored', label: 'Goals' }, { key: 'shots', label: 'Total shots' },
  { key: 'shots_on_target', label: 'Shots on target' }, { key: 'xg', label: 'Expected goals (xG)', digits: 2 },
  { key: 'non_penalty_xg', label: 'Non-penalty xG', digits: 2 },
  { key: 'passes_attempted', label: 'Pass attempts' }, { key: 'completed_passes', label: 'Completed passes' },
  { key: 'pass_completion_pct', label: 'Pass completion', digits: 1, suffix: '%' },
]

export function metricValue(team: TeamMetrics, key: MetricKey, digits = 0, suffix = '') {
  const value = team[key]
  return value == null || !Number.isFinite(value) ? 'Unavailable' : value.toFixed(digits) + suffix
}

const matchSections = [
  ['match-stats','Match statistics'], ['match-insights','Tactical insights'],
  ['match-timeline','Timeline'], ['match-shots','Shot map'],
  ['match-passing','Passing network'], ['match-lineups','Lineups'],
]
function jumpToSection(target: string) {
  const element = document.getElementById(target)
  if (!element) return () => {}
  if (element instanceof HTMLDetailsElement) element.open = true
  const align = () => element.scrollIntoView({ block: 'start' })
  align()
  element.focus({ preventScroll: true })

  // Earlier sections can expand as their requests finish. Keep the selected
  // section aligned until layout settles or the reader takes control.
  let frame = 0
  const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => {
    if (!frame) frame = window.requestAnimationFrame(() => { frame = 0; align() })
  })
  for (const [id] of matchSections) {
    if (id === target) break
    const preceding = document.getElementById(id)
    if (preceding) observer?.observe(preceding)
  }
  const stop = () => {
    observer?.disconnect()
    if (frame) window.cancelAnimationFrame(frame)
    window.clearTimeout(timeout)
    for (const event of ['wheel', 'touchstart', 'pointerdown', 'keydown']) window.removeEventListener(event, stop)
  }
  const timeout = window.setTimeout(stop, 15000)
  for (const event of ['wheel', 'touchstart', 'pointerdown', 'keydown']) window.addEventListener(event, stop, { passive: true })
  return stop
}

export function MatchCenter({ id }: { id: number }) {
  const section=new URLSearchParams(window.location.hash.split('?')[1] || '').get('section')
  const match = useResource<Match>(paths.match(id))
  const stats = useResource<MatchMetrics>(match.status === 'success' ? paths.metrics(id) : null)
  const [activeSection, setActiveSection] = useState<string | null>(null)
  const stopJump = useRef<(() => void) | null>(null)
  function navigateToSection(target: string) {
    stopJump.current?.()
    stopJump.current = jumpToSection(target)
  }
  useEffect(() => () => { stopJump.current?.(); stopJump.current = null }, [id])
  useEffect(() => {
    if (match.status !== 'success') return
    let frame = 0
    const update = () => {
      frame = 0
      const nav = document.querySelector('.match-jump-nav')
      const threshold = Math.max(100, (nav?.getBoundingClientRect().bottom ?? 0) + 24)
      let current: string | null = null
      for (const [target] of matchSections) {
        const element = document.getElementById(target)
        if (element && element.getBoundingClientRect().top <= threshold) current = target
      }
      setActiveSection(current)
    }
    const schedule = () => { if (!frame) frame = window.requestAnimationFrame(update) }
    schedule()
    window.addEventListener('scroll', schedule, { passive: true })
    window.addEventListener('resize', schedule)
    return () => {
      window.removeEventListener('scroll', schedule)
      window.removeEventListener('resize', schedule)
      if (frame) window.cancelAnimationFrame(frame)
    }
  }, [match.status, id])

  useEffect(()=>{
    if(match.status==='success' && section==='insights') document.getElementById('match-insights')?.scrollIntoView()
  },[match.status,section])
  return <>
    <a href={match.status==='success'?scopedHash('matches',{competition:match.data.competition_id,season:match.data.season_id}):'#matches'} className="back-link"><Icon name="arrow" /> Match Explorer</a>
    {match.status === 'loading' && <Panel><RequestState status="loading" retry={match.retry} /></Panel>}
    {match.status === 'error' && <Panel><RequestState status="error" message={match.message} retry={match.retry} /></Panel>}
    {match.status === 'success' && <>
      <PageHeader eyebrow="Match workspace / 02" title="Match Center" description="Source-backed match context and team performance." />
      <DataFreshness status={stats.status} fetchedAt={stats.fetchedAt}
        onRefresh={()=>refreshResourceScope('/matches/'+id+'/', [stats.resourcePath])} />
      <Panel className="scoreboard">
        <div className="scoreboard-meta"><Badge tone="cyan">{match.data.competition_name || 'Competition unavailable'}</Badge>
          <span>{match.data.season_name || 'Season unavailable'} · {matchDate(match.data.date)}</span></div>
        <div className="scoreboard-score">
          <h2><EntityMark kind="team" name={match.data.home_team_name} /><a className="team-link" href={profileHash('team',match.data.home_team_id,{competition:match.data.competition_id,season:match.data.season_id})}>{teamName(match.data.home_team_name,match.data.home_team_id)}</a></h2>
          <div className="score-display">{score(match.data.home_score)} <span>:</span> {score(match.data.away_score)}</div>
          <h2><EntityMark kind="team" name={match.data.away_team_name} /><a className="team-link" href={profileHash('team',match.data.away_team_id,{competition:match.data.competition_id,season:match.data.season_id})}>{teamName(match.data.away_team_name,match.data.away_team_id)}</a></h2>
        </div>
        <div className="scoreboard-foot">StatsBomb match reference <strong>{match.data.match_id}</strong></div>
      </Panel>
      <nav className="match-jump-nav" aria-label="Match workflows">
        <div className="match-jump-links">{matchSections.map(([target,label])=><a key={target} href={'#'+target} aria-current={activeSection === target ? 'location' : undefined} onClick={e=>{
          e.preventDefault(); navigateToSection(target)
        }}>{label}</a>)}</div>
        <label className="match-jump-select">Jump to section
          <select defaultValue="" onChange={e=>{ if(e.target.value) navigateToSection(e.target.value); e.target.value='' }}>
            <option value="">Choose a section</option>
            {matchSections.map(([target,label])=><option key={target} value={target}>{label}</option>)}
          </select>
        </label>
        <a href={briefHash(id)}>Create intelligence brief</a>
      </nav>
      <div id="match-stats" tabIndex={-1} className="match-section-anchor"><Panel className="comparison-panel">
        <SectionHeader eyebrow="Team performance" title="Match statistics"
          description="Calculated from recorded events and the source match score." />
        {stats.status === 'loading' && <RequestState status="loading" retry={stats.retry} />}
        {stats.status === 'error' && <RequestState status="error" message={stats.message} retry={stats.retry} />}
        {stats.status === 'success' && (() => {
          const home = stats.data.team.teams.find(t => t.team_id === match.data.home_team_id)
          const away = stats.data.team.teams.find(t => t.team_id === match.data.away_team_id)
          if (!home || !away) return <StateMessage kind="empty" title="Team metrics unavailable">The response does not contain both teams.</StateMessage>
          return <>
            <div className="comparison-table" role="table" aria-label="Team statistics">
              <div className="comparison-row comparison-head" role="row"><span role="columnheader">{home.team_name || 'Home'}</span>
                <span role="columnheader">Metric</span><span role="columnheader">{away.team_name || 'Away'}</span></div>
              {metrics.map(m => <div className="comparison-row" role="row" key={m.key}>
                <strong role="cell" className={home[m.key] == null ? 'unavailable' : ''}>{metricValue(home, m.key, m.digits, m.suffix)}</strong>
                <span role="rowheader">{m.label}</span>
                <strong role="cell" className={away[m.key] == null ? 'unavailable' : ''}>{metricValue(away, m.key, m.digits, m.suffix)}</strong>
              </div>)}
            </div>
            <div className="method-note"><Icon name="info" /><div><strong>Methodology & coverage</strong>
              <p>Pass completion uses classified passes. Classified samples: {home.classified_passes ?? 'unavailable'} and {away.classified_passes ?? 'unavailable'}.
                Unclassified passes: {home.unclassified_passes ?? 'unavailable'} and {away.unclassified_passes ?? 'unavailable'}. These are excluded from completion. Shot and xG metrics exclude shootouts. Unavailable values are shown explicitly.</p>
              <p>Metric version {stats.data.team.metric_version}. Event locations do not provide continuous player tracking.</p>
              {stats.data.team.warnings.map(w => <p className="coverage-warning" key={w}>{w}</p>)}</div></div>
          </>
        })()}
      </Panel></div>
      <div id="match-insights" tabIndex={-1} className="match-section-anchor"><TacticalInsights key={'TacticalInsights:' + id} match={match.data} /></div>
      <div id="match-timeline" tabIndex={-1} className="match-section-anchor"><MatchTimeline key={'MatchTimeline:' + id} match={match.data} /></div>
      <div id="match-shots" tabIndex={-1} className="match-section-anchor"><ShotAnalysis key={'ShotAnalysis:' + id} match={match.data} /></div>
      <div id="match-passing" tabIndex={-1} className="match-section-anchor"><PassingNetwork key={'PassingNetwork:' + id} match={match.data} /></div>
      <details id="match-lineups" tabIndex={-1} className="panel lineup-disclosure match-section-anchor">
        <summary><span className="lineup-icon"><Icon name="team" /></span>
          <span><strong>Match lineups</strong><small>Players listed in the source match</small></span>
          <Icon name="chevron" className="lineup-chevron" /></summary>
        {stats.status==='success' && <div className="lineup-teams">
          {[match.data.home_team_id,match.data.away_team_id].map(teamId=><div key={teamId}>
            <h3>{teamId===match.data.home_team_id ? teamName(match.data.home_team_name,teamId) : teamName(match.data.away_team_name,teamId)}</h3>
            <div className="lineup-players">{(stats.data.player.players as {team_id:number;player_id:number;player_name:string|null}[]).filter(p=>p.team_id===teamId).map(p=>
              <a key={p.player_id} href={profileHash('player',p.player_id,
                {competition:match.data.competition_id,season:match.data.season_id},p.team_id)}>
                {p.player_name || 'Player '+p.player_id}</a>)}</div>
          </div>)}
        </div>}
        {stats.status==='loading' && <p role="status">Loading lineups…</p>}
        {stats.status==='error' && <RequestState status="error" message={stats.message} retry={stats.retry} />}
      </details>
    </>}
  </>
}
