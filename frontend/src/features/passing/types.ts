import type { Page } from '../../api/client'

export interface NetworkNode {
  team_id: number; player_id: number; name: string | null; average_pass_origin: number[] | null
  completed_passes_sent: number | null; completed_passes_received: number | null
  network_involvement: number | null; origin_samples: number | null; network_sent: number | null
}
export interface NetworkEdge {
  team_id: number; source_player_id: number; recipient_player_id: number
  completed_passes: number; team_completed_share: number
}
export interface PassingMetrics {
  attempts: number | null; completed: number | null; incomplete: number | null; unknown: number | null
  completion_pct: number | null; progressive_passes: number | null
}
export interface NetworkPlayer {
  team_id: number; player_id: number; name: string | null; passing: PassingMetrics
  completed_received: number | null; visible_involvement: number | null
}
export interface NetworkResponse {
  match_id: number; network_version: string; coverage_complete: boolean; coordinate_system: string
  nodes: NetworkNode[]; edges: Page<NetworkEdge>; warnings: string[]
  view: { metrics: PassingMetrics; players: NetworkPlayer[]; most_connected: NetworkPlayer[]
    visible_edges: number | null; visible_completed: number | null; min_volume: number }
}
