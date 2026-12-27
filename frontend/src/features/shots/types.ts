export type ShotCategory = 'goal' | 'saved' | 'blocked' | 'off_target' | 'unclassified'
export type ShotSide = 'home' | 'away'
export interface ShotRecord {
  match_id: number; event_id: string; team_id: number; team_name: string | null
  player_id: number | null; player_name: string | null; side: ShotSide; period: number
  timestamp: string | null; outcome: { id: number; name: string } | null
  category: ShotCategory; penalty: boolean | null; shot_type: string | null; body_part: string | null
  xg: number | null; source_location: number[] | null; location: number[] | null
  source_end_location: number[] | null
}
export interface ShotMetrics {
  shots: number | null; goals: number | null; shots_on_target: number | null
  shots_off_target: number | null; blocked_shots: number | null; unclassified_shots: number | null
  xg: number | null; average_xg_per_shot: number | null
}
export interface ShotResponse {
  match_id: number; source: Record<string, unknown> | null
  analytics: { metric_version: string; coverage_complete: boolean; warnings: string[] }
  map: { map_version: string; coverage_complete: boolean; coordinate_system: string; records: ShotRecord[]; warnings: string[] }
  selection: { side: ShotSide | null; category: ShotCategory | null; metrics: ShotMetrics
    teams: { team_id: number; team_name: string | null; metrics: ShotMetrics }[] }
}
