import { useEffect, useState } from 'react'
import { AppShell } from './components/AppShell'
import { PageHeader, Panel, StateMessage } from './components/ui'
import { navigation } from './navigation'
import { Foundation } from './pages/Foundation'

function currentPage() {
  const id = window.location.hash.slice(1)
  return navigation.some(item => item.id === id) ? id : 'foundation'
}

export default function App() {
  const [page, setPage] = useState(currentPage)
  useEffect(() => {
    const onChange = () => { setPage(currentPage()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  const item = navigation.find(entry => entry.id === page)
  return <AppShell page={page}>
    {page === 'foundation' ? <Foundation /> : <>
      <PageHeader eyebrow="Planned workspace" title={item?.label ?? 'Workspace'}
        description={item?.description ?? 'This page is planned for a later milestone.'} />
      <Panel><StateMessage kind="empty" title="Coming in a later milestone">
        This navigation destination is reserved. Explore the <a href="#foundation">design system preview</a> for the current UI foundation.
      </StateMessage></Panel>
      {page === 'matches' && <p className="planned-note">Match Center will be available from match selection when Match Explorer is implemented.</p>}
    </>}
  </AppShell>
}
