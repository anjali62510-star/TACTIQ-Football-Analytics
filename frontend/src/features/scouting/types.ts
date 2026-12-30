export interface ScopeMatch {
  match_id:number; date:string|null; competition_id:number; season_id:number
  competition_name:string|null; season_name:string|null; side:'home'|'away'; opponent_id:number; opponent_name:string|null
}
export interface MetricAggregate { total:number|null; per_match:number|null; eligible_matches:number; selected_matches:number }
export interface SpatialSummary { counts:Record<string,number>; total:number|null; mapped:number|null; eligible_matches:number; selected_matches:number }
export interface ScoutingMatch extends ScopeMatch {
  source_revision:string|null; snapshot_fingerprint:string|null; metrics:Record<string,number|null>; warnings:string[]
}
export interface EvidenceRef { match_id:number; source_revision:string|null; snapshot_fingerprint:string|null
  metric:string; value:number; matches_rule:boolean; event_ids:string[] }
export interface Finding { kind:'recurrence'|'variation'; rule_id:string; title:string; team_id:number; sample_size:number; matching_matches:number
  coverage:{ eligible:number; selected:number }; evidence:EvidenceRef[]; methodology:string }
export interface ScoutingReport {
  sample_context?: import('../comparison/types').SampleContext|null
  team_id:number; team_name:string|null; version:string; selected_matches:number
  excluded_count:number; exclusions:{match_id:number;reason:string}[]; competitions:{competition_id:number;season_id:number;matches:number}[]
  metrics:Record<string,MetricAggregate>; derived:Record<string,number|null>
  variability:Record<string,Record<string,number>|null>
  fingerprint:Record<string,SpatialSummary|Record<string,number>|null>
  matches:ScoutingMatch[]; findings:Finding[]; warnings:string[] }
export interface Scope { team:string; competition:string; season:string; side:string }
export const emptyScope:Scope = { team:'', competition:'', season:'', side:'' }
