import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { navigation, navigationGroups } from '../navigation'
import { GlobalSearch } from '../features/workspace/GlobalSearch'
import { ReferenceLinks } from '../features/workspace/ReferenceLinks'
import { BrandMark, Icon } from './Icon'
import { IconButton } from './ui'

export function AppShell({ page, children }: { page: string; children: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(false)
  const toggleRef = useRef<HTMLButtonElement>(null)
  const closeRef = useRef<HTMLButtonElement>(null)
  const sidebarRef = useRef<HTMLElement>(null)
  const current = navigation.find(item => item.id === page)
  const hash = typeof window === 'undefined' ? '' : window.location.hash
  const matchDetail = page === 'matches' && hash.startsWith('#match/')
  const teamDetail = page === 'teams' && hash.startsWith('#team/')
  const playerDetail = page === 'players' && hash.startsWith('#player/')
  const detail = matchDetail ? 'Match Center' : teamDetail ? 'Team Profile' : playerDetail ? 'Player Profile' : null
  const closeMenu = () => {
    setMenuOpen(false)
    window.requestAnimationFrame(() => toggleRef.current?.focus())
  }
  useEffect(() => {
    if (!menuOpen) return
    closeRef.current?.focus()
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); closeMenu() }
      if (e.key !== 'Tab') return
      const controls = Array.from(sidebarRef.current?.querySelectorAll<HTMLElement>('a[href], button:not([disabled])') || [])
      const first = controls[0], last = controls[controls.length - 1]
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last?.focus() }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first?.focus() }
    }
    const desktop = window.matchMedia('(min-width: 42.01rem)')
    const onResize = () => { if (desktop.matches) setMenuOpen(false) }
    window.addEventListener('keydown', handleKey)
    desktop.addEventListener('change', onResize)
    return () => { window.removeEventListener('keydown', handleKey); desktop.removeEventListener('change', onResize) }
  }, [menuOpen])
  return <div className={'app-shell' + (collapsed ? ' app-shell--collapsed' : '')}>
    <a className="skip-link" href="#main-content" onClick={e => {
      e.preventDefault(); document.getElementById('main-content')?.focus()
    }}>Skip to content</a>
    <aside ref={sidebarRef} className={'sidebar' + (menuOpen ? ' sidebar--open' : '')} id="sidebar"
      aria-label="TACTIQ navigation">
      <a className="brand" href="#overview" onClick={() => setMenuOpen(false)} aria-label="TACTIQ overview">
        <BrandMark /><span className="brand-text">TACTIQ<small>FOOTBALL INTELLIGENCE</small></span>
      </a>
      <button ref={closeRef} className="sidebar-close" type="button" onClick={closeMenu} aria-label="Close navigation"><Icon name="close" /></button>
      <div className="sidebar-scroll">
        <nav aria-label="Main navigation">
          {navigationGroups.map(group => <div className="nav-group" key={group}>
            <div className="nav-heading">{group}</div>
            {navigation.filter(item => item.group === group).map(item => <a key={item.id}
              className={'nav-link' + (page === item.id ? ' nav-link--active' : '')}
              href={'#' + item.id} aria-label={collapsed ? item.label : undefined} title={collapsed ? item.label : undefined} aria-current={page === item.id ? 'page' : undefined}
              onClick={() => { if (menuOpen) window.requestAnimationFrame(() => document.getElementById('main-content')?.focus()); setMenuOpen(false) }}><Icon name={item.icon} /><span>{item.label}</span></a>)}
          </div>)}
        </nav>
      </div>
      <div className="sidebar-footer"><div className="footer-mark"><Icon name="sliders" /></div>
        <div><strong>TACTIQ workspace</strong><span>Football intelligence</span></div></div>
    </aside>
    {menuOpen && <button className="nav-backdrop" aria-label="Close navigation" onClick={closeMenu} tabIndex={-1} />}
    <div className="workspace" inert={menuOpen || undefined}>
      <header className="topbar">
        <div className="topbar-left"><div className="menu-toggle"><IconButton buttonRef={toggleRef} label={menuOpen ? 'Close navigation' : 'Open navigation'}
          icon={menuOpen ? 'close' : 'menu'} aria-expanded={menuOpen} aria-controls="sidebar"
          onClick={() => setMenuOpen(!menuOpen)} /></div>
          <div className="sidebar-collapse"><IconButton label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} icon="menu"
            aria-expanded={!collapsed} aria-controls="sidebar" onClick={() => setCollapsed(!collapsed)} /></div>
          <nav aria-label="Breadcrumb" className="breadcrumb"><a href="#overview">Workspace</a><Icon name="chevron" />
            {detail ? <><a href={'#' + page}>{current?.label}</a><Icon name="chevron" /><strong>{detail}</strong></> :
              <strong>{current?.label || 'Workspace'}</strong>}</nav>
        </div>
        <GlobalSearch />
        <span className="topbar-context" title="Imported StatsBomb Open Data. Historical matches do not update live."><span className="status-dot" /> Historical dataset <span className="live-context">· Live feed unavailable</span></span>
      </header>
      <main id="main-content" tabIndex={-1} className="main-content">{children}
        {['matches','teams','players','compare','competition-intelligence','opposition','scouting','player-scouting','brief'].includes(page) && <ReferenceLinks />}
      </main>
    </div>
  </div>
}
