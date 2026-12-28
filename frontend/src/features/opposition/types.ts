import type { ScoutingReport } from '../scouting/types'
import type { Insight } from '../insights/types'
import type { Metric, Participation } from '../playerScouting/types'
export interface OppositionReport {
  team_id:number; team_name:string|null; available_matches:number; scouting:ScoutingReport
  preparation:{version:string;venues:Record<string,unknown>;shot_conversion_pct:number|null;defensive_distribution:Record<string,number|null>}
  contributors:{player_id:number;name:string|null;reasons:string[];participation:Participation;metrics:Record<string,Metric>;match_ids:number[]}[]
  match_observations:(Insight & {source_revision:string|null;snapshot_fingerprint:string|null})[]
  limitations:string[]
}
