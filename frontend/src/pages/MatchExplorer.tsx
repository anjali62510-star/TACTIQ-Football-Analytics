import { useEffect, useMemo, useRef, useState } from 'react'
import { paths } from '../api/client'
import type { Competition, Page, Season } from '../api/client'
import { useResource } from '../api/useResource'
import { DataFreshness } from '../components/DataFreshness'
import { RequestState } from '../components/RequestState'
import { Icon } from '../components/Icon'
import { Badge, Button, PageHeader, Panel, SearchInput, SelectField, StateMessage } from '../components/ui'
import { defaultFilters, discoverMatches, sortOptions, teamsInScope, updateScope, readDiscovery, discoveryHash } from '../features/matches/discovery'
import type { DiscoveryFilters, MatchSort, ResultFilter } from '../features/matches/discovery'
import { useMatchArchive } from '../features/matches/useMatchArchive'
import { scopedHash } from '../features/workspace/state'

export function matchDate(date: string | null) {
  if (!date) return 'Date unavailable'
  const parsed = new Date(date + 'T12:00:00Z')
  return Number.isNaN(parsed.valueOf()) ? 'Date unavailable' :
    new Intl.DateTimeFormat('en', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(parsed)
}
export function teamName(name: string | null, id: number) { return name || 'Team ' + id }
export function score(value: number | null) { return value === null ? '—' : String(value) }

const resultOptions = [
  { value: '', label: 'All results' }, { value: 'home', label: 'Home win' },
  { value: 'draw', label: 'Draw' }, { value: 'away', label: 'Away win' },
]

export function MatchExplorer({ selected, active }: { selected: number | null; active: boolean }) {
  const [filters, setFilters] = useState<DiscoveryFilters>(() => readDiscovery(window.location.hash))
  const [page, setPage] = useState(0)
  const visited = useRef(active)
  if (active) visited.current = true
  const archive = useMatchArchive(active)
  const competitions = useResource<Page<Competition>>(visited.current ? paths.competitions() : null)
  const seasons = useResource<Page<Season>>(filters.competition ? paths.seasons(Number(filters.competition)) : null)
  const records = archive.status === 'success' ? archive.data : []
  const matches = useMemo(() => discoverMatches(records, filters), [records, filters])
  const teams = teamsInScope(records, filters.competition, filters.season)
  const countCompetition = (id: number) => records.filter(m => m.competition_id === id).length
  const countSeason = (id: number) => records.filter(m => String(m.competition_id) === filters.competition && m.season_id === id).length
  useEffect(() => {
    const sync=()=>{ if(window.location.hash==='#matches' || window.location.hash.startsWith('#matches?')) {
      setFilters(readDiscovery(window.location.hash));setPage(0)
    }}
    window.addEventListener('hashchange',sync)
    return ()=>window.removeEventListener('hashchange',sync)
  },[])
  const update = (next: DiscoveryFilters, typing=false) => {
    setFilters(next); setPage(0)
    const hash=discoveryHash(next)
    if(typing) window.history.replaceState(null,'',hash)
    else if(window.location.hash!==hash) window.location.hash=hash
  }
  const clear = () => update({ ...defaultFilters, sort: filters.sort })
  const activeFilters = Boolean(filters.search.trim() || filters.competition || filters.season || filters.team || filters.result)
  const competitionName = competitions.status === 'success' ?
    competitions.data.items.find(c => String(c.competition_id) === filters.competition)?.name : null
  const seasonName = seasons.status === 'success' ?
    seasons.data.items.find(s => String(s.season_id) === filters.season)?.name : null
  const teamLabel = teams.find(t => String(t.id) === filters.team)?.name
  const chips: { label: string; clear: () => void }[] = []
  if (filters.search.trim()) chips.push({ label: 'Search: ' + filters.search.trim(), clear: () => update({ ...filters, search: '' }) })
  if (filters.competition) chips.push({ label: competitionName || 'Competition ' + filters.competition,
    clear: () => update(updateScope(filters, records, '', '')) })
  if (filters.season) chips.push({ label: seasonName || 'Season ' + filters.season,
    clear: () => update(updateScope(filters, records, filters.competition, '')) })
  if (filters.team) chips.push({ label: teamLabel || 'Team ' + filters.team, clear: () => update({ ...filters, team: '' }) })
  if (filters.result) chips.push({ label: resultOptions.find(r => r.value === filters.result)?.label || filters.result,
    clear: () => update({ ...filters, result: '' }) })
  const pageCount = Math.max(1, Math.ceil(matches.length / 12))
  const currentPage = Math.min(page, pageCount - 1)
  const visible = matches.slice(currentPage * 12, (currentPage + 1) * 12)

  return <>
    <PageHeader eyebrow="Match workspace / 01" title="Match Explorer"
      description="Search the match archive, refine your view and open a source-backed Match Center." />
    <DataFreshness status={archive.status} fetchedAt={archive.fetchedAt} onRefresh={archive.refresh} />
    <Panel className="explorer-panel">
      <div className="explorer-toolbar">
        <div><div className="eyebrow">Match archive</div><h2>Discover matches</h2></div>
        {archive.status === 'success' && <Badge tone="cyan"><span role="status">{matches.length} matching</span></Badge>}
      </div>
      <div className="discovery-search">
        <SearchInput label="Search matches" placeholder="Team, competition, season or match ID" value={filters.search}
          onChange={search => update({ ...filters, search },true)} />
        {filters.search && <Button variant="ghost" onClick={() => update({ ...filters, search: '' })}>Clear search</Button>}
      </div>
      <div className="discovery-filters">
        <SelectField label="Competition" value={filters.competition}
          onChange={competition => update(updateScope(filters, records, competition, ''))}
          options={[{ value: '', label: 'All competitions' }, ...(competitions.status === 'success' ?
            competitions.data.items.map(c => ({ value: String(c.competition_id),
              label: (c.name || 'Competition ' + c.competition_id) + ' (' + countCompetition(c.competition_id) + ')' })) : [])]} />
        <SelectField label="Season" value={filters.season} disabled={!filters.competition || seasons.status !== 'success'}
          onChange={season => update(updateScope(filters, records, filters.competition, season))}
          options={[{ value: '', label: 'All seasons' }, ...(filters.competition && seasons.status === 'success' ?
            seasons.data.items.map(s => ({ value: String(s.season_id),
              label: (s.name || 'Season ' + s.season_id) + ' (' + countSeason(s.season_id) + ')' })) : [])]} />
        <SelectField label="Team" value={filters.team} onChange={team => update({ ...filters, team })}
          options={[{ value: '', label: 'All teams' }, ...teams.map(t => ({ value: String(t.id), label: t.name }))]} />
        <SelectField label="Match result" value={filters.result}
          onChange={result => update({ ...filters, result: result as ResultFilter })} options={resultOptions} />
      </div>
      {competitions.status === 'error' && <RequestState status="error" message={competitions.message} retry={competitions.retry} />}
      {filters.competition && seasons.status === 'error' && <RequestState status="error" message={seasons.message} retry={seasons.retry} />}
      {activeFilters && <div className="active-filters" aria-label="Active filters">
        <span>Active filters</span>{chips.map(chip => <button type="button" key={chip.label}
          className="filter-chip" onClick={chip.clear} aria-label={'Remove ' + chip.label}>{chip.label} <Icon name="close" /></button>)}
        <Button variant="ghost" onClick={clear}>Clear all filters</Button>
      </div>}
      <div className="results-toolbar"><div><h3>Match results</h3><p>Results use the recorded score, including draws before shootouts.</p></div>
        <SelectField label="Sort by" value={filters.sort} onChange={sort => update({ ...filters, sort: sort as MatchSort })}
          options={sortOptions} /></div>
      {archive.status === 'loading' && <RequestState status="loading" retry={archive.retry} />}
      {archive.status === 'error' && <RequestState status="error" message={archive.message} retry={archive.retry} />}
      {archive.status === 'success' && (visible.length === 0 ?
        <div><StateMessage kind="empty" title="No matching matches">
          {activeFilters ? 'Try removing a filter or changing your search.' : 'The local archive has no imported matches.'}
        </StateMessage>{activeFilters && <Button onClick={clear}>Clear all filters</Button>}</div> :
        <div className="match-list">{visible.map(m => <a key={m.match_id} href={scopedHash('match/'+m.match_id,{competition:m.competition_id,season:m.season_id})}
          className={'match-row' + (selected === m.match_id ? ' match-row--selected' : '')}>
          <div className="match-context"><span>{m.competition_name || 'Competition ' + m.competition_id} · {m.season_name || 'Season ' + m.season_id}</span>
            <span>{matchDate(m.date)} · ID {m.match_id}</span></div>
          <div className="match-pair"><strong>{teamName(m.home_team_name, m.home_team_id)}</strong>
            <span className="score-chip">{score(m.home_score)} <span>:</span> {score(m.away_score)}</span>
            <strong>{teamName(m.away_team_name, m.away_team_id)}</strong></div>
          <div className="match-indicator">{selected === m.match_id && <span>Selected</span>}<Icon name="chevron" /></div>
        </a>)}</div>)}
      {archive.status === 'success' && pageCount > 1 && <div className="pagination">
        <Button disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Previous</Button>
        <span>Page {currentPage + 1} of {pageCount}</span>
        <Button disabled={currentPage + 1 >= pageCount} onClick={() => setPage(currentPage + 1)}>Next</Button>
      </div>}
    </Panel>
  </>
}
