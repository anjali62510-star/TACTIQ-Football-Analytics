export const categories = ['attacking', 'passing', 'defensive', 'match_control', 'player'] as const
export type Category = typeof categories[number]
export interface Evidence {
  metric: string; value: number; unit: string; dataset: string
  entity_id: number | null; period: number | null; event_ids: string[]; formula: string | null; zone?: string | null
}
export interface DistributionRow { entity_id: number; zone: string; count: number; completed: number | null; share: number; denominator: number }
export interface Insight {
  insight_id: string; match_id: number; team_id: number | null; player_id: number | null
  team_name: string | null; player_name: string | null; category: Category
  title: string; explanation: string; evidence: Evidence[]; significance: 'notable' | 'strong'
  rule_id: string; rule_version: string; sample_size: number; sample_unit: string
  coverage_complete: boolean; limitations: string[]; methodology?: string | null
  coverage?: Record<string, number> | null; distribution?: DistributionRow[] | null
}
export interface InsightPage {
  match_id: number; source: Record<string, string | null> | null; rule_version: string
  thresholds: Record<string, number>; warnings: string[]
  items: Insight[]; total: number; limit: number; offset: number
}
