export type Severity = 'critical'|'warning'|'informational'
export interface Issue { id:string; rule:string; severity:Severity; description:string; entity:string; match_id:number|null;
  count:number; source_ids:string[]; investigation:string; detected_at:string }
export interface Run { run_id:string; generated_at:string; rules_version:string; match_id:number|null; match_ids:number[];
  severity_counts:Record<Severity,number>; comparison?:{ previous_run_id:string; new:number; resolved:number; changed:number }|null }
export interface Coverage { present:number; total:number }
export interface Overview { counts:Record<string,number>; coverage:Record<string,Coverage>; source_revisions:string[];
  latest_ingestion_at:string|null; ingestion_status:Record<string,number>|null; matches_with_provenance:number; latest_run:Run|null }
export interface Page<T> { items:T[]; total:number; limit:number; offset:number }
export interface Report extends Run { rules:Record<string,string>; issues:Issue[]; limitations:string[]; audits:{match_id:number; events:number;
  players:number; shots:number; passes:number; missing_xg:number; unknown_shots:number; unknown_passes:number;
  missing_location:number; missing_player:number; source_revision:string|null; declared_complete:boolean;
  reconciliation:Record<string,string> }[] }
export interface Module { module:string; source_matches:number; sample_size:number; available_observations:number;
  missing_required_fields:number|null; unavailable_classifications:number|null; calculation_available:boolean|null;
  methodology:string; limitations:string[] }
export interface Reliability { run_id:string|null; modules:Module[]; limitations:string[] }
export type Entity = 'competition'|'season'|'match'|'team'|'player'|'event'|'ingestion_run'
export interface Provenance { entity_type:Entity; entity_id:string; total:number; limit:number; offset:number;
  records:{identifiers:Record<string,string|number|null>; source:Record<string,string|null>|null;
    links:{label:string;href:string}[]; methodology:string[]}[] }
