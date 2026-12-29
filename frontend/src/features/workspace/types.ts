import type { Match } from '../../api/client'
export interface Dashboard {
  scope:{competition_id:number|null;season_id:number|null}
  counts:{matches:number;teams:number;players:number;matches_with_events:number;matches_with_provenance:number}
  catalog:{competition_id:number;name:string|null;season_id:number;season_name:string|null;matches:number}[]
  recent_matches:Match[]
  quality:{run_id:string;generated_at:string;match_ids:number[];severity_counts:Record<string,number>}|null
  coverage_note:string
}
export type EntityType='competition'|'team'|'player'|'match'
export interface SearchResults {
  query:string
  groups:{type:EntityType;items:{id:number;title:string;detail:string;href:string}[];has_more:boolean}[]
}
