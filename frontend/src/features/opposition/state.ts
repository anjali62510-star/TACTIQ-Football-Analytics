import { readScouting, scoutingHash, scopeQuery } from '../scouting/state'
import type { Scope } from '../scouting/types'
import { queryPath } from '../../api/client'

export function readOpposition(hash:string) { return readScouting(hash.replace(/^#opposition/, '#scouting')) }
export function oppositionHash(scope:Scope, ids:number[]) { return scoutingHash(scope,ids).replace('#scouting','#opposition') }
export function oppositionPath(scope:Scope, ids:number[], brief=false) {
  if (!scope.team || !ids.length) return null
  const base = queryPath('/opposition/' + scope.team + (brief ? '/brief' : ''),scopeQuery(scope))
  const p = new URLSearchParams()
  ids.forEach(id => p.append('match_id',String(id)))
  return base + (base.includes('?') ? '&' : '?') + p
}
