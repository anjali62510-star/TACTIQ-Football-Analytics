import { queryPath } from '../../api/client'
import { emptyScope } from './types'
import type { Scope } from './types'

const positive = (v:string|null) => v && /^\d+$/.test(v) && Number.isSafeInteger(Number(v)) && Number(v)>0 ? v : ''
export function readScouting(hash:string):{ scope:Scope; matches:number[]|null; run:boolean } {
  const params = new URLSearchParams(hash.replace(/^#?scouting\??/, ''))
  const side = params.get('side')
  const matches = [...new Set(params.getAll('match').map(positive).filter(Boolean).map(Number))].slice(0,100)
  return { scope:{ ...emptyScope, team:positive(params.get('team')), competition:positive(params.get('competition')),
    season:positive(params.get('season')), side:side === 'home' || side === 'away' ? side : '' },
    matches:matches.length ? matches : null, run:params.get('run') === '1' && !!positive(params.get('team')) }
}
export function scopeQuery(scope:Scope) {
  return { competition_id:scope.competition || undefined, season_id:scope.season || undefined, side:scope.side || undefined }
}
export function catalogPath(scope:Scope) {
  return scope.team ? queryPath('/teams/' + scope.team + '/scouting-matches', { ...scopeQuery(scope), limit:200 }) : null
}
export function analysisPath(scope:Scope, matches:number[]|null) {
  if (!scope.team) return null
  const base = queryPath('/teams/' + scope.team + '/scouting', scopeQuery(scope))
  const params = new URLSearchParams()
  matches?.forEach(id => params.append('match_id', String(id)))
  return base + (params.size ? (base.includes('?') ? '&' : '?') + params.toString() : '')
}
export function scoutingHash(scope:Scope, matches:number[]) {
  const p = new URLSearchParams({ team:scope.team, run:'1' })
  if (scope.competition) p.set('competition',scope.competition)
  if (scope.season) p.set('season',scope.season)
  if (scope.side) p.set('side',scope.side)
  matches.forEach(id => p.append('match',String(id)))
  return '#scouting?' + p.toString()
}
export function metricText(value:number|null|undefined, digits=1) {
  return value == null || !Number.isFinite(value) ? 'Unavailable' : Number(value.toFixed(digits)).toString()
}
export function metricLabel(key:string) {
  const special:Record<string,string> = { xg:'xG', non_penalty_xg:'Non-penalty xG', shot_goals:'Shot goals',
    shot_goals_minus_xg:'Shot goals minus xG', pass_completion_pct:'Pass completion',
    average_xg_per_shot:'Average xG per shot', goals_scored:'Goals', fouls_committed:'Fouls committed' }
  return special[key] || key.replaceAll('_',' ').replace(/^./, c => c.toUpperCase())
}
