import type { Exposure, SampleContext } from '../comparison/types'
export interface Metric { total:number|null; per_appearance:number|null; eligible_matches:number; appearances:number }
export interface Participation { listed_matches:number; appearances:number|null; confirmed_appearances:number; unknown_appearances:number;
  starts:number|null; substituted_on:number|null; substituted_off:number|null; playing_seconds:number|null }
export interface ScoutPlayer { player_id:number; name:string|null; positions:string[];
  teams:{team_id:number;name:string|null}[]; participation:Participation; metrics:Record<string,Metric> }
export interface ScoutMatch { match_id:number; date:string|null; competition_id:number; season_id:number; team_id:number;
  team_name:string|null; opponent_id:number; opponent_name:string|null; positions:string[]; started:boolean|null;
  appearance_status?:'confirmed'|'listed'|'unknown'|null; side?:'home'|'away'|null
  substituted_on:boolean|null; substituted_off:boolean|null; playing_seconds:number|null; metrics:Record<string,number|null>;
  source_revision:string|null; snapshot_fingerprint:string|null; warnings:string[] }
export interface Finding { metric:string; title:string; eligible_matches:number; selected_appearances:number; rule:string;
  evidence:{match_id:number; value:number}[] }
export interface PlayerReport {
  exposure?:Exposure|null; sample_context?:SampleContext|null; player_id:number; name:string|null; version:string; participation:Participation;
  metrics:Record<string,Metric>; derived:Record<string,number|null>;
  consistency:Record<string,{minimum:number;maximum:number;population_sd:number}|null>;
  findings:Finding[]; matches:ScoutMatch[]; warnings:string[] }
