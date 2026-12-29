import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { navigation } from '../navigation'
import { GlobalSearch } from '../features/workspace/GlobalSearch'
import { ReferenceLinks } from '../features/workspace/ReferenceLinks'
import { BrandMark, Icon } from './Icon'
import { Badge, IconButton } from './ui'

export function AppShell({ page, children }: { page: string; children: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false)
  const toggleRef = useRef<HTMLButtonElement>(null)
  const closeRef = useRef<HTMLButtonElement>(null)
  const closeMenu = () => {
    setMenuOpen(false)
    window.requestAnimationFrame(() => toggleRef.current?.focus())
  }
  const current = navigation.find(item => item.id === page) ?? navigation[navigation.length - 1]
  useEffect(() => {
    if (!menuOpen) return
    closeRef.current?.focus()
    const handleKey = (e: KeyboardEvent) => { if (e.key === 'Escape') closeMenu() }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [menuOpen])
  return <div className="app-shell">
    <a className="skip-link" href="#main-content" onClick={e => {
      e.preventDefault(); document.getElementById('main-content')?.focus()
    }}>Skip to content</a>
    <aside className={'sidebar' + (menuOpen ? ' sidebar--open' : '')} id="sidebar">
      <a className="brand" href="#overview" onClick={() => setMenuOpen(false)} aria-label="TACTIQ overview">
        <BrandMark /><span className="brand-text">TACTIQ<small>FOOTBALL INTELLIGENCE</small></span>
      </a>
      <button ref={closeRef} className="sidebar-close" type="button" onClick={closeMenu} aria-label="Close navigation"><Icon name="close" /></button>
      <div className="sidebar-scroll">
        <nav aria-label="Main navigation">
          {['Workspace', 'Analysis', 'Reference'].map(group => <div className="nav-group" key={group}>
            <div className="nav-heading">{group}</div>
            {navigation.filter(item => item.group === group).map(item => <a key={item.id}
              className={'nav-link' + (page === item.id ? ' nav-link--active' : '')}
              href={'#' + item.id} aria-current={page === item.id ? 'page' : undefined}
              onClick={() => setMenuOpen(false)}><Icon name={item.icon} /><span>{item.label}</span>
              {page === item.id && <span className="active-indicator" />}</a>)}
          </div>)}
        </nav>
      </div>
      <div className="sidebar-footer"><div className="footer-mark"><Icon name="sliders" /></div>
        <div><strong>TACTIQ workspace</strong><span>Football intelligence</span></div></div>
    </aside>
    {menuOpen && <button className="nav-backdrop" aria-label="Close navigation" onClick={closeMenu} />}
    <div className="workspace">
      <header className="topbar">
        <div className="topbar-left"><div className="menu-toggle"><IconButton buttonRef={toggleRef} label={menuOpen ? 'Close navigation' : 'Open navigation'}
          icon={menuOpen ? 'close' : 'menu'} aria-expanded={menuOpen} aria-controls="sidebar"
          onClick={() => setMenuOpen(!menuOpen)} /></div>
          <nav aria-label="Breadcrumb" className="breadcrumb"><span>Workspace</span><Icon name="chevron" /><strong>{current.label}</strong></nav>
        </div>
        <GlobalSearch />
        <Badge tone="cyan"><span className="status-dot" /> Workspace</Badge>
      </header>
      <main id="main-content" tabIndex={-1} className="main-content">{children}
        {['matches','teams','players','compare','competition-intelligence','opposition','scouting','player-scouting','brief'].includes(page) && <ReferenceLinks />}
      </main>
    </div>
  </div>
}
