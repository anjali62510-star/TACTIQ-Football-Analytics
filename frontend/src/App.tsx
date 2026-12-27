import { useEffect, useState } from 'react'
import { AppShell } from './components/AppShell'
import { PageHeader, Panel, StateMessage } from './components/ui'
import { navigation } from './navigation'
import { Foundation } from './pages/Foundation'
import { MatchExplorer } from './pages/MatchExplorer'
import { MatchCenter } from './pages/MatchCenter'

function route() {
  const hash = window.location.hash.slice(1)
  const match = /^match\/(\d+)$/.exec(hash)
  if (match && Number.isSafeInteger(Number(match[1])) && Number(match[1]) > 0)
    return { page: 'matches', matchId: Number(match[1]) }
  return { page: navigation.some(item => item.id === hash) ? hash : 'matches', matchId: null }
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
    {location.matchId !== null ? <MatchCenter key={location.matchId} id={location.matchId} /> :
      location.page === 'matches' ? <MatchExplorer selected={selected} /> :
      location.page === 'foundation' ? <Foundation /> : <>
        <PageHeader eyebrow="Planned workspace" title={item?.label ?? 'Workspace'}
          description={item?.description ?? 'This page is planned for a later milestone.'} />
        <Panel><StateMessage kind="empty" title="Coming in a later milestone">
          Explore the <a href="#matches">Match Explorer</a> or the <a href="#foundation">design system preview</a>.
        </StateMessage></Panel>
      </>}
  </AppShell>
}
