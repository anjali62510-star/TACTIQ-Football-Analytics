export interface Page<T> { items: T[]; total: number; limit: number; offset: number }
export interface Competition { competition_id: number; name: string | null; country: string | null }
export interface Season { season_id: number; name: string | null }
export interface Match {
  match_id: number; competition_id: number; season_id: number
  home_team_id: number; away_team_id: number; date: string | null
  home_score: number | null; away_score: number | null
  home_team_name: string | null; away_team_name: string | null
  competition_name: string | null; season_name: string | null
}
export interface TeamMetrics {
  team_id: number; team_name: string | null
  goals_scored: number | null; goal_difference: number | null
  shots: number | null; shots_on_target: number | null
  xg: number | null; non_penalty_xg: number | null
  passes_attempted: number | null; completed_passes: number | null
  unclassified_passes: number | null; classified_passes: number | null
  pass_completion_pct: number | null
}
export interface MatchMetrics {
  match_id: number; source: Record<string, unknown> | null
  team: { match_id: number; metric_version: string; teams: TeamMetrics[]; warnings: string[] }
  player: Record<string, unknown>; shots: Record<string, unknown>; passing: Record<string, unknown>
}
export interface MatchFilters { competition_id?: number; season_id?: number; team_id?: number; date?: string; limit?: number; offset?: number }

export function queryPath(path: string, params: Record<string, string | number | undefined>) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) if (value !== undefined) query.set(key, String(value))
  const suffix = query.toString()
  return path + (suffix ? '?' + suffix : '')
}

export function apiHref(path: string) { return base + path }

export class ApiError extends Error {
  constructor(message: string, public readonly status: number) { super(message); this.name = 'ApiError' }
}

const base = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/+$/, '')
export let resourceGeneration = 0
export const resourceCache = new Map<string, { data: unknown; expires: number }>()

async function requestJson<T>(path: string, signal?: AbortSignal, method = 'GET'): Promise<T> {
  let response: Response
  try {
    response = await fetch(base + path, { method, signal, headers: { Accept: 'application/json' } })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ApiError('Cannot reach the TACTIQ API. Check that the backend is running.', 0)
  }
  if (!response.ok) {
    let message = 'The API request failed (' + response.status + ').'
    try {
      const body = await response.json() as { error?: { message?: string } }
      if (body.error?.message) message = body.error.message
    } catch { /* Keep the status-based message for non-JSON responses. */ }
    throw new ApiError(message, response.status)
  }
  if (method !== 'GET') { resourceGeneration++; resourceCache.clear() }
  try { return await response.json() as T }
  catch { throw new ApiError('The API returned an unreadable response.', response.status) }
}

import type { PlayerFilters } from '../features/players/types'

import type { TeamFilters } from '../features/teams/types'

export const paths = {
  teams: (filters: TeamFilters = {}) => queryPath('/teams', { ...filters }),
  team: (id: number) => '/teams/' + id,
  teamMetrics: (id: number, filters: TeamFilters = {}) => queryPath('/teams/' + id + '/metrics', { ...filters }),
  teamMatches: (id: number, filters: TeamFilters & { side?: string; outcome?: string; sort?: string } = {}) =>
    queryPath('/teams/' + id + '/matches', { ...filters }),
  players: (filters: PlayerFilters = {}) => queryPath('/players', { ...filters }),
  playerTeams: () => '/players/teams?limit=200',
  player: (id: number) => '/players/' + id,
  playerMetrics: (id: number) => '/players/' + id + '/metrics',
  playerMatches: (id: number, limit = 50, offset = 0) => queryPath('/players/' + id + '/matches', { limit, offset }),
  competitions: () => '/competitions?limit=200',
  seasons: (id: number) => '/competitions/' + id + '/seasons?limit=200',
  matches: (filters: MatchFilters = {}) => queryPath('/matches', { ...filters }),
  match: (id: number) => '/matches/' + id,
  shots: (id: number) => '/matches/' + id + '/shots',
  metrics: (id: number) => '/matches/' + id + '/metrics',
}

export function getJson<T>(path: string, signal?: AbortSignal) { return requestJson<T>(path, signal) }
export function postJson<T>(path: string, signal?: AbortSignal) { return requestJson<T>(path, signal, 'POST') }
