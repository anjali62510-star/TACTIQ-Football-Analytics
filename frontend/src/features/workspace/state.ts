export interface WorkspaceScope { competition:number|null; season:number|null }
export function positiveId(value:string|null):number|null {
  const n=Number(value)
  return value && /^\d+$/.test(value) && Number.isSafeInteger(n) && n>0 ? n : null
}
export function readWorkspace(hash:string):WorkspaceScope {
  const p=new URLSearchParams(hash.split('?')[1] || '')
  const competition=positiveId(p.get('competition'))
  return {competition,season:competition?positiveId(p.get('season')):null}
}
export function workspaceHash(scope:WorkspaceScope) {
  const p=new URLSearchParams()
  if(scope.competition) p.set('competition',String(scope.competition))
  if(scope.competition && scope.season) p.set('season',String(scope.season))
  return '#overview'+(p.size?'?'+p:'')
}
export function scopedHash(page:string,scope:WorkspaceScope, extra:Record<string,string>={}) {
  const p=new URLSearchParams(extra)
  if(scope.competition) p.set('competition',String(scope.competition))
  if(scope.competition && scope.season) p.set('season',String(scope.season))
  return '#'+page+(p.size?'?'+p:'')
}
export function teamWorkflow(page:'scouting'|'opposition', team:number, scope:WorkspaceScope) {
  return scopedHash(page,scope,{team:String(team)})
}
export function playerWorkflow(id:number,scope:WorkspaceScope={competition:null,season:null},team:number|null=null) {
  return scopedHash('player-scouting/'+id,scope,team?{team:String(team)}:{})
}

export function profileHash(kind:'team'|'player',id:number,scope:WorkspaceScope,team:number|null=null) {
  return scopedHash(kind+'/'+id,scope,team?{team:String(team)}:{})
}
export function matchSection(id:number,section:'insights') {
  return '#match/'+id+'?section='+section
}
export function briefHash(id:number) { return '#brief?match='+id }
