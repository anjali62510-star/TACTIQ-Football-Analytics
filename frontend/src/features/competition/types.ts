import type { SourceCoverage } from '../comparison/types'
export interface SeasonCoverage { season_id:number; name:string|null; matches:number; event_matches:number; provenance_matches:number }
export interface CompetitionItem { competition_id:number; name:string|null; country:string|null; matches:number; seasons:SeasonCoverage[] }
export interface AggregateMetric { total:number|null; per_match:number|null; eligible_matches:number; matches:number }
export interface Overview {
  coverage?:SourceCoverage|null; competition_id:number; competition_name:string|null; season_id:number|null; seasons:number[];
  matches:number; teams:number; listed_players:number; metrics:Record<string,AggregateMetric>; pass_completion_pct:number|null;
  venues:Record<string,{matches:number;metrics:Record<string,AggregateMetric>;derived:Record<string,number|null>}>;
  outcomes:Record<string,number>; warnings:string[] }
export interface BoardItem {
  source_coverage?:SourceCoverage|null; ranking_eligible?:boolean; id:number; name:string|null; appearances:number|null; listed_matches:number;
  metrics:Record<string,number|null>; coverage:Record<string,number> }
export interface BoardPage { items:BoardItem[]; total:number; limit:number; offset:number; sort:string; order:'asc'|'desc' }
export interface CompetitionMatch { match_id:number; competition_id:number; season_id:number; home_team_id:number; away_team_id:number;
  home_team_name:string|null; away_team_name:string|null; competition_name:string|null; season_name:string|null; date:string|null;
  home_score:number|null; away_score:number|null; has_events:boolean; has_provenance:boolean }
export interface TrendMatch { match_id:number; date:string|null; home_team_id:number; away_team_id:number; home_name:string|null;
  away_name:string|null; home_outcome:string|null; metrics:Record<string,number|null>; halves:Record<string,Record<string,number|null>>;
  source_revision:string|null; snapshot_fingerprint:string|null }
export interface Measure { metric:string; value:number|null; eligible_matches:number; selected_matches:number; formula:string;
  evidence:{match_id:number;value:number|null}[] }
export interface Trends { coverage?:SourceCoverage|null; competition_id:number; season_id:number|null; version:string; matches:TrendMatch[]; measures:Measure[] }
