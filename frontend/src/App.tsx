import { useEffect, useState } from 'react'
import { AppShell } from './components/AppShell'
import { PageHeader, Panel, StateMessage } from './components/ui'
import { navigation } from './navigation'
import { Foundation } from './pages/Foundation'
import { MatchExplorer } from './pages/MatchExplorer'
import { MatchCenter } from './pages/MatchCenter'
import { PlayerDirectory } from './pages/PlayerDirectory'
import { PlayerProfile } from './pages/PlayerProfile'
import { TeamDirectory } from './pages/TeamDirectory'
import { TeamProfile } from './pages/TeamProfile'
import { ComparisonStudio } from './pages/ComparisonStudio'
import { IntelligenceBrief } from './pages/IntelligenceBrief'
import { ScoutingIntelligence } from './pages/ScoutingIntelligence'
import { PlayerScouting } from './pages/PlayerScouting'
import { OppositionAnalysis } from './pages/OppositionAnalysis'
import { CompetitionIntelligence } from './pages/CompetitionIntelligence'
import { DataQuality } from './pages/DataQuality'
import { Overview } from './pages/Overview'
import { Methodology } from './pages/Methodology'

function route() {
  const hash = window.location.hash.slice(1)
  if (!hash || hash === 'overview' || hash.startsWith('overview?'))
    return { page:'overview', matchId:null, teamId:null, playerId:null, invalid:false }
  const team = /^team\/(\d+)(?:\?|$)/.exec(hash)
  if (team && Number.isSafeInteger(Number(team[1])) && Number(team[1]) > 0)
    return { page: 'teams', teamId: Number(team[1]), playerId: null, matchId: null, invalid: false }
  const player = /^player\/(\d+)(?:\?|$)/.exec(hash)
  if (player && Number.isSafeInteger(Number(player[1])) && Number(player[1]) > 0)
    return { page: 'players', teamId: null, playerId: Number(player[1]), matchId: null, invalid: false }
  const match = /^match\/(\d+)(?:\?|$)/.exec(hash)
  if (match && Number.isSafeInteger(Number(match[1])) && Number(match[1]) > 0)
    return { page: 'matches', matchId: Number(match[1]), teamId: null, playerId: null, invalid: false }
  if (hash === 'player-scouting' || hash.startsWith('player-scouting?') || /^player-scouting\/\d+(\?|$)/.test(hash)) return { page:'player-scouting', matchId:null, teamId:null, playerId:null, invalid:false }
  if (hash.startsWith('matches?')) return { page:'matches', matchId:null, teamId:null, playerId:null, invalid:false }
  if (hash.startsWith('brief?')) return { page:'brief', matchId:null, teamId:null, playerId:null, invalid:false }
  if (hash.startsWith('competition-intelligence?')) return { page:'competition-intelligence', matchId:null, teamId:null, playerId:null, invalid:false }
  if (hash.startsWith('opposition?')) return { page:'opposition', matchId:null, teamId:null, playerId:null, invalid:false }
  if (hash.startsWith('scouting?')) return { page:'scouting', matchId:null, teamId:null, playerId:null, invalid:false }
  if (hash.startsWith('compare?')) return { page: 'compare', matchId: null, teamId: null, playerId: null, invalid: false }
  return { page: navigation.some(item => item.id === hash) ? hash : 'matches', matchId: null, teamId: null, playerId: null, invalid: hash.startsWith('match/') || hash.startsWith('player/') || hash.startsWith('team/') }
}

export default function App() {
  const [location, setLocation] = useState(route)
  const [selected, setSelected] = useState<number | null>(location.matchId)
  useEffect(() => {
    const onChange = () => {
      const next = route()
      setLocation(next)
      if (next.matchId !== null) setSelected(next.matchId)
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  const item = navigation.find(entry => entry.id === location.page)
  return <AppShell page={location.page}>
    {location.page === 'matches' ? <>
      <div hidden={location.matchId !== null}>
        {location.invalid && <Panel><StateMessage kind="empty" title="Invalid match link">
          Choose a match below or <a href="#matches">return to the archive</a>.
        </StateMessage></Panel>}
        <MatchExplorer selected={selected} active={location.matchId === null} />
      </div>
      {location.matchId !== null && <MatchCenter key={window.location.hash} id={location.matchId} />}
    </> : location.page === 'teams' ? (location.teamId !== null ? <TeamProfile key={window.location.hash} id={location.teamId} /> : <TeamDirectory />) : location.page === 'players' ? (location.playerId !== null ? <PlayerProfile key={window.location.hash} id={location.playerId} /> : <PlayerDirectory />) :
      location.page === 'methodology' ? <Methodology /> : location.page === 'overview' ? <Overview key={window.location.hash} /> : location.page === 'data-quality' ? <DataQuality /> : location.page === 'competition-intelligence' ? <CompetitionIntelligence key={window.location.hash} /> : location.page === 'opposition' ? <OppositionAnalysis /> : location.page === 'player-scouting' ? <PlayerScouting key={window.location.hash} /> : location.page === 'scouting' ? <ScoutingIntelligence /> : location.page === 'brief' ? <IntelligenceBrief key={window.location.hash} /> : location.page === 'compare' ? <ComparisonStudio /> : location.page === 'foundation' ? <Foundation /> : <>
        <PageHeader eyebrow="Planned workspace" title={item?.label ?? 'Workspace'}
          description={item?.description ?? 'This page is planned for a later milestone.'} />
        <Panel><StateMessage kind="empty" title="Coming in a later milestone">
          Explore the <a href="#matches">Match Explorer</a> or the <a href="#foundation">design system preview</a>.
        </StateMessage></Panel>
      </>}
  </AppShell>
}
