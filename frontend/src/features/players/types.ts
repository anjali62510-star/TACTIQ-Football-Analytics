export interface PlayerTeam { team_id: number; name: string | null }
export interface PlayerIdentity {
  player_id: number; name: string | null; nickname: string | null
  teams: PlayerTeam[]; positions: string[]; listed_matches: number
}
export interface PlayerMetrics {
  goals: number | null
  assists: number | null
  shots: number | null
  shots_on_target: number | null
  shots_off_target: number | null
  blocked_shots: number | null
  unclassified_shots: number | null
  passes_attempted: number | null
  completed_passes: number | null
  incomplete_passes: number | null
  unclassified_passes: number | null
  key_passes: number | null
  tackles: number | null
  interceptions: number | null
  recoveries: number | null
  clearances: number | null
  blocks: number | null
  fouls_committed: number | null
  yellow_cards: number | null
  red_cards: number | null
  progressive_passes: number | null
  xg: number | null
  non_penalty_xg: number | null
  pass_completion_pct: number | null
  shot_accuracy_pct: number | null
}
export interface PlayerAggregate {
  source_coverage?:import('../comparison/types').SourceCoverage|null; metric_eligible_matches?:Record<string,number>;
  exposure?: import('../comparison/types').Exposure|null
  player_id: number; metric_version: string; warnings: string[]; metrics: PlayerMetrics
  participation: { listed_matches: number; appearances: number | null; starts: number | null
    substituted_on: number | null; substituted_off: number | null; playing_seconds: number | null }
}
export interface PlayerPerformance {
  match_id: number; date: string | null; competition_id: number; competition_name: string | null
  season_id: number; team_id: number; team_name: string | null; opponent_id: number; opponent_name: string | null
  appearance_status?: 'confirmed'|'listed'|'unknown'|null
  started: boolean | null; substituted_on: boolean | null; substituted_off: boolean | null
  playing_seconds: number | null; metrics: PlayerMetrics; warnings: string[]
}
export interface PlayerFilters { q?: string; team_id?: number; competition_id?: number; season_id?: number; limit?: number; offset?: number }
export function playerValue(value: number | null | undefined, digits = 0, suffix = '') {
  return value == null || !Number.isFinite(value) ? 'Unavailable' : value.toFixed(digits) + suffix
}
export function playingTime(seconds: number | null) {
  return seconds == null ? 'Unavailable' : (seconds / 60).toFixed(1) + ' min'
}
export function appearance(row: PlayerPerformance) {
  if (row.appearance_status === 'unknown') return 'Unavailable'
  if (row.appearance_status === 'confirmed' && row.started !== true && row.substituted_on !== true) return 'Confirmed · role unavailable'
  return row.started === true ? 'Started' : row.substituted_on === true ? 'Substitute appearance' :
    row.started === false && row.substituted_on === false ? 'Listed only' : 'Unavailable'
}
