import { useLayoutEffect, useState } from 'react'
import { getJson, queryPath } from '../../api/client'
import type { NetworkResponse } from './types'

export interface NetworkFilters { team?: number; player?: number; min: number }

export async function fetchNetwork(id: number, filters: NetworkFilters, signal: AbortSignal) {
  let offset = 0
  let first: NetworkResponse | null = null
  const items: NetworkResponse['edges']['items'] = []
  while (true) {
    const path = queryPath('/matches/' + id + '/passing-network', { limit: 200, offset,
      team_id: filters.team, player_id: filters.player, min_volume: filters.min })
    const page = await getJson<NetworkResponse>(path, signal)
    if (page.match_id !== id) throw new Error('The network response does not match this match.')
    first ??= page
    if (page.edges.total !== first.edges.total) throw new Error('The network changed while loading. Retry.')
    items.push(...page.edges.items)
    offset += page.edges.items.length
    if (offset >= page.edges.total) return { ...first, edges: { ...first.edges, items } }
    if (!page.edges.items.length) throw new Error('The network changed while loading. Retry.')
  }
}

export function useNetwork(id: number, filters: NetworkFilters) {
  const key = JSON.stringify([id, filters.team, filters.player, filters.min])
  const [state, setState] = useState<{ key: string; data?: NetworkResponse; error?: string }>({ key: '' })
  const [attempt, setAttempt] = useState(0)
  const { team, player, min } = filters
  useLayoutEffect(() => {
    const controller = new AbortController()
    setState({ key })
    fetchNetwork(id, { team, player, min }, controller.signal).then(data => {
      if (!controller.signal.aborted) setState({ key, data })
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) setState({ key, error: error instanceof Error ? error.message : 'Network unavailable.' })
    })
    return () => controller.abort()
  }, [id, team, player, min, key, attempt])
  return { ...(state.key === key ? state : { key }), retry: () => setAttempt(n => n + 1) }
}
