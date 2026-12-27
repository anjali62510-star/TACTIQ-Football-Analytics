import type { NetworkEdge, NetworkNode } from './types'

export type Point = [number, number]
export function originPoint(value: number[] | null): Point | null {
  if (!value || value.length < 2) return null
  const [x, y] = value
  return Number.isFinite(x) && Number.isFinite(y) && x >= 0 && x <= 120 && y >= 0 && y <= 80 ? [x, y] : null
}
export function edgeWidth(volume: number) {
  return Number.isFinite(volume) && volume > 0 ? 0.35 + Math.min(1.65, Math.sqrt(volume) * 0.22) : 0
}
export function edgePath(from: Point, to: Point): string | null {
  const dx = to[0] - from[0], dy = to[1] - from[1], distance = Math.hypot(dx, dy)
  if (!Number.isFinite(distance) || distance < 6) return null
  const ux = dx / distance, uy = dy / distance, inset = 2.5
  const bend = Math.min(3.5, distance * 0.13)
  return `M ${from[0] + ux * inset} ${from[1] + uy * inset} Q ${(from[0] + to[0]) / 2 - uy * bend} ${(from[1] + to[1]) / 2 + ux * bend} ${to[0] - ux * inset} ${to[1] - uy * inset}`
}
export function drawableEdges(nodes: NetworkNode[], edges: NetworkEdge[]) {
  const lookup = new Map(nodes.map(n => [n.player_id, n]))
  return edges.flatMap(edge => {
    const source = lookup.get(edge.source_player_id), target = lookup.get(edge.recipient_player_id)
    const a = originPoint(source?.average_pass_origin ?? null), b = originPoint(target?.average_pass_origin ?? null)
    const width = edgeWidth(edge.completed_passes)
    const path = a && b ? edgePath(a, b) : null
    return source && target && source.team_id === edge.team_id && target.team_id === edge.team_id && width && path
      ? [{ ...edge, path, width }] : []
  })
}
