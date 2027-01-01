export interface TeamIdentity { team_id: number; name: string | null }
export interface TeamDirectoryItem extends TeamIdentity { matches: number }
export interface TeamMetrics {
  goals_scored: number | null
  goals_conceded: number | null
  goal_difference: number | null
  shots: number | null
  shots_on_target: number | null
  shots_off_target: number | null
  blocked_shots: number | null
  unclassified_shots: number | null
  shots_with_xg: number | null
  shot_goals: number | null
  passes_attempted: number | null
  completed_passes: number | null
  incomplete_passes: number | null
  unclassified_passes: number | null
  key_passes: number | null
  progressive_passes: number | null
  progressive_evaluable: number | null
  progressive_unknown: number | null
  tackles: number | null
  interceptions: number | null
  recoveries: number | null
  clearances: number | null
  blocks: number | null
  fouls_committed: number | null
  yellow_cards: number | null
  red_cards: number | null
  xg: number | null
  non_penalty_xg: number | null
  pass_completion_pct: number | null
  conversion_pct: number | null
  goals_minus_xg: number | null
}
export interface TeamRecord {
  source_coverage?:import('../comparison/types').SourceCoverage|null; metric_eligible_matches?:Record<string,number>; matches: number; home_matches: number; away_matches: number
  wins: number | null; draws: number | null; losses: number | null; metrics: TeamMetrics }
export interface TeamTrend { match_id: number; date: string | null; side: string; outcome: string | null
  goals_scored: number | null; goals_conceded: number | null; xg: number | null }
export interface TeamAggregate extends TeamRecord { team_id: number; metric_version: string; warnings: string[]
  by_side: Record<'home' | 'away', TeamRecord | null>; trend: TeamTrend[] }
export interface TeamPerformance { match_id: number; date: string | null; competition_id: number; competition_name: string | null
  season_id: number; side: 'home' | 'away'; opponent_id: number; opponent_name: string | null
  outcome: string | null; home_score: number | null; away_score: number | null; metrics: TeamMetrics; warnings: string[] }
export interface TeamFilters { q?: string; competition_id?: number; season_id?: number; limit?: number; offset?: number }
export function teamValue(value: number | null | undefined, digits = 0, suffix = '') {
  return value == null || !Number.isFinite(value) ? 'Unavailable' : value.toFixed(digits) + suffix
}
export function chartWidth(value: number | null, max: number) {
  return value == null || max <= 0 ? 0 : Math.max(0, Math.min(100, value / max * 100))
}
export function teamScore(row: TeamPerformance) {
  return row.home_score == null || row.away_score == null ? 'Unavailable' :
    row.side === 'home' ? row.home_score + ' – ' + row.away_score : row.away_score + ' – ' + row.home_score
}
