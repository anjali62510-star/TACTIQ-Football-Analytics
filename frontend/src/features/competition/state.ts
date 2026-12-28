import { queryPath } from '../../api/client'
export type Tab = 'overview'|'leaderboards'|'trends'|'matches'
export type Kind = 'team'|'player'
export interface Scope { competition:number|null; season:number|null; tab:Tab }
export const tabs:Tab[] = ['overview','leaderboards','trends','matches']
export const sorts:Record<Kind,string[]> = {
  team:['goals_scored','goals_conceded','shots','xg','non_penalty_xg','pass_completion_pct','tackles','interceptions','recoveries','clearances','blocks'],
  player:['goals','assists','shots','xg','key_passes','completed_passes','progressive_passes','tackles','interceptions','recoveries','clearances','blocks']
}
export function readCompetition(hash:string):Scope {
  const p=new URLSearchParams(hash.split('?')[1] || '')
  const id=(key:string) => { const v=Number(p.get(key)); return Number.isSafeInteger(v) && v>0 ? v : null }
  const tab=p.get('tab') as Tab
  return {competition:id('competition'),season:id('season'),tab:tabs.includes(tab)?tab:'overview'}
}
export function competitionHash(s:Scope) {
  const p=new URLSearchParams()
  if(s.competition) p.set('competition',String(s.competition))
  if(s.season) p.set('season',String(s.season))
  if(s.tab !== 'overview') p.set('tab',s.tab)
  return '#competition-intelligence' + (p.size ? '?'+p : '')
}
export function competitionPath(s:Scope, section='', extra:Record<string,string|number|undefined>={}) {
  return s.competition ? queryPath('/competition-intelligence/'+s.competition+section,
    {season_id:s.season || undefined,...extra}) : null
}
export function label(k:string) {
  const special:Record<string,string>={xg:'xG',non_penalty_xg:'Non-penalty xG',pass_completion_pct:'Pass completion',
    goals_scored:'Goals scored',goals_conceded:'Goals conceded',shot_goals:'Shot goals'}
  return special[k] || k.replaceAll('_',' ').replace(/^./,x=>x.toUpperCase())
}
export function value(n:number|null|undefined,digits=1) { return n==null ? 'Unavailable' : Number(n.toFixed(digits)).toString() }
