import type { Match } from '../../api/client'

export type ResultFilter = '' | 'home' | 'draw' | 'away'
export type MatchSort = 'newest' | 'oldest' | 'home' | 'away' | 'competition' | 'goals-high' | 'goals-low'
export interface DiscoveryFilters {
  search: string
  competition: string
  season: string
  team: string
  result: ResultFilter
  sort: MatchSort
}

export const defaultFilters: DiscoveryFilters = {
  search: '', competition: '', season: '', team: '', result: '', sort: 'newest',
}
export const sortOptions: { value: MatchSort; label: string }[] = [
  { value: 'newest', label: 'Newest first' }, { value: 'oldest', label: 'Oldest first' },
  { value: 'home', label: 'Home team A–Z' }, { value: 'away', label: 'Away team A–Z' },
  { value: 'competition', label: 'Competition A–Z' },
  { value: 'goals-high', label: 'Highest total goals' }, { value: 'goals-low', label: 'Lowest total goals' },
]

const normalize = (value: string | null) => (value ?? '').trim().toLocaleLowerCase('en')

export function matchResult(match: Match): ResultFilter {
  if (match.home_score == null || match.away_score == null) return ''
  return match.home_score > match.away_score ? 'home' : match.home_score < match.away_score ? 'away' : 'draw'
}

function totalGoals(match: Match): number | null {
  return match.home_score == null || match.away_score == null ? null : match.home_score + match.away_score
}

// Missing values sort last in both directions.
function compare<T>(a: T | null, b: T | null, cmp: (a: T, b: T) => number, direction = 1) {
  if (a === null) return b === null ? 0 : 1
  if (b === null) return -1
  return direction * cmp(a, b)
}
const textCompare = (a: string, b: string) => a.localeCompare(b, 'en', { sensitivity: 'base' })
const numberCompare = (a: number, b: number) => a - b

export function discoverMatches(matches: readonly Match[], filters: DiscoveryFilters): Match[] {
  const query = normalize(filters.search)
  const found = matches.filter(m => {
    const fields = [m.home_team_name, m.away_team_name, m.competition_name, m.season_name,
      String(m.match_id), [m.home_team_name, m.away_team_name].filter(Boolean).join(' ')]
    return (!query || fields.some(field => normalize(field).includes(query))) &&
      (!filters.competition || String(m.competition_id) === filters.competition) &&
      (!filters.season || String(m.season_id) === filters.season) &&
      (!filters.team || [m.home_team_id, m.away_team_id].some(id => String(id) === filters.team)) &&
      (!filters.result || matchResult(m) === filters.result)
  })
  return found.sort((a, b) => {
    let order = 0
    switch (filters.sort) {
      case 'newest': order = compare(a.date, b.date, textCompare, -1); break
      case 'oldest': order = compare(a.date, b.date, textCompare); break
      case 'home': order = compare(a.home_team_name, b.home_team_name, textCompare); break
      case 'away': order = compare(a.away_team_name, b.away_team_name, textCompare); break
      case 'competition': order = compare(a.competition_name, b.competition_name, textCompare); break
      case 'goals-high': order = compare(totalGoals(a), totalGoals(b), numberCompare, -1); break
      case 'goals-low': order = compare(totalGoals(a), totalGoals(b), numberCompare); break
    }
    return order || b.match_id - a.match_id
  })
}

export function teamsInScope(matches: readonly Match[], competition: string, season: string) {
  const teams = new Map<number, string | null>()
  for (const m of matches) {
    if (competition && String(m.competition_id) !== competition) continue
    if (season && String(m.season_id) !== season) continue
    teams.set(m.home_team_id, m.home_team_name)
    teams.set(m.away_team_id, m.away_team_name)
  }
  return [...teams].map(([id, name]) => ({ id, name: name || 'Team ' + id }))
    .sort((a, b) => textCompare(a.name, b.name) || a.id - b.id)
}

export function updateScope(filters: DiscoveryFilters, matches: readonly Match[], competition: string, season: string): DiscoveryFilters {
  const team = teamsInScope(matches, competition, season).some(t => String(t.id) === filters.team) ? filters.team : ''
  return { ...filters, competition, season, team }
}

export function readDiscovery(hash:string):DiscoveryFilters {
  const p=new URLSearchParams(hash.split('?')[1] || '')
  const id=(k:string)=>{const v=p.get(k); return v && /^\d+$/.test(v) && Number.isSafeInteger(Number(v)) && Number(v)>0 ? v : ''}
  const result=p.get('result') as ResultFilter
  const sort=p.get('sort') as MatchSort
  return {...defaultFilters, search:p.get('search') || '', competition:id('competition'),
    season:id('competition')?id('season'):'', team:id('team'),
    result:['home','draw','away'].includes(result)?result:'',
    sort:sortOptions.some(o=>o.value===sort)?sort:'newest'}
}
export function discoveryHash(f:DiscoveryFilters) {
  const p=new URLSearchParams()
  for(const [key,value] of Object.entries(f)) if(value && value!==defaultFilters[key as keyof DiscoveryFilters]) p.set(key,value)
  return '#matches'+(p.size?'?'+p:'')
}
