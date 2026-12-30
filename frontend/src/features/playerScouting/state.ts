import { queryPath } from '../../api/client'

export const sorts = ['name','appearances','playing_seconds','goals','assists','shots','xg','goal_contribution','passes_attempted','tackles'] as const
export const labels: Record<string,string> = { playing_seconds:'Estimated playing time', goal_contribution:'Goal contributions',
  passes_attempted:'Pass attempts', completed_passes:'Completed passes', progressive_passes:'Progressive passes',
  non_penalty_xg:'Non-penalty xG', xg:'xG', shots_on_target:'Shots on target', pass_completion_pct:'Pass completion',
  key_passes:'Key passes', through_balls:'Through balls', fouls_committed:'Fouls committed',
  yellow_cards:'Yellow cards', red_cards:'Red cards' }
export function label(key:string) { return labels[key] || key.replaceAll('_',' ').replace(/^./, s => s.toUpperCase()) }
export function value(n:number|null|undefined, digits=0) { return n == null ? 'Unavailable' : n.toFixed(digits) }
export interface Filters { q:string; team:string; competition:string; season:string; position:string; minimum:string; minutes:string; sort:string; order:string; offset:number }
export const defaults: Filters = { q:'',team:'',competition:'',season:'',position:'',minimum:'1',minutes:'',sort:'name',order:'asc',offset:0 }
export function readFilters(hash:string): Filters {
  const p = new URLSearchParams(hash.split('?')[1] || '')
  const f = {...defaults}
  for (const k of ['q','team','competition','season','position','minimum','minutes','sort','order'] as const) {
    if (p.has(k)) f[k] = p.get(k) || ''
  }
  const offset = Number(p.get('offset') || 0)
  f.offset = Number.isSafeInteger(offset) && offset >= 0 ? offset : 0
  if (!(sorts as readonly string[]).includes(f.sort)) f.sort = 'name'
  if (!['asc','desc'].includes(f.order)) f.order = 'asc'
  return f
}
export function filterQuery(f:Filters) {
  return { q:f.q || undefined, team_id:f.team ? Number(f.team) : undefined,
    competition_id:f.competition ? Number(f.competition) : undefined, season_id:f.season ? Number(f.season) : undefined,
    position:f.position || undefined, min_appearances:Number(f.minimum || 1),
    min_estimated_minutes:f.minutes ? Number(f.minutes) : undefined, sort:f.sort, order:f.order, limit:24, offset:f.offset }
}
export function directoryHash(f:Filters) {
  const p = new URLSearchParams()
  for (const [k,v] of Object.entries(f)) if (v !== defaults[k as keyof Filters] && v !== '') p.set(k,String(v))
  return '#player-scouting' + (p.size ? '?' + p : '')
}
export function playerHash(id:number, f:Filters, matches:number[] = []) {
  const p = new URLSearchParams(directoryHash(f).split('?')[1] || '')
  if (matches.length) p.set('matches',matches.join(','))
  return '#player-scouting/' + id + (p.size ? '?' + p : '')
}
export function readPlayerHash(hash:string) {
  const match = /^#player-scouting\/(\d+)/.exec(hash)
  const p = new URLSearchParams(hash.split('?')[1] || '')
  const ids = (p.get('matches') || '').split(',').map(Number).filter(n => Number.isSafeInteger(n) && n > 0)
  return { id:match ? Number(match[1]) : null, filters:readFilters(hash), matches:[...new Set(ids)] }
}
export function reportPath(id:number, f:Filters, matches:number[]) {
  const p = new URLSearchParams()
  if (f.team) p.set('team_id',f.team)
  if (f.competition) p.set('competition_id',f.competition)
  if (f.season) p.set('season_id',f.season)
  for (const mid of matches) p.append('match_id',String(mid))
  return '/player-scouting/' + id + (p.size ? '?' + p : '')
}
export function directoryPath(f:Filters) { return queryPath('/player-scouting',filterQuery(f)) }
