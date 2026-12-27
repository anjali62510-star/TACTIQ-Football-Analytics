import type { ShotCategory } from './types'

export const categoryLabels: Record<ShotCategory, string> = {
  goal: 'Goal', saved: 'Saved', blocked: 'Blocked', off_target: 'Off target', unclassified: 'Unclassified',
}

// Both teams attack toward x=120 in the source coordinate system.
export function shotPosition(location: number[] | null): [number, number] | null {
  if (!location || location.length < 2) return null
  const [x, y] = location
  return Number.isFinite(x) && Number.isFinite(y) && x >= 0 && x <= 120 && y >= 0 && y <= 80 ? [x, y] : null
}

export function markerRadius(xg: number | null) {
  return xg != null && Number.isFinite(xg) && xg >= 0 && xg <= 1 ? 1.4 + 2.6 * Math.sqrt(xg) : 1.4
}

export function periodClock(timestamp: string | null) {
  const match = timestamp?.match(/^(\d+):(\d{2}):(\d{2})/)
  return match ? Math.floor((Number(match[1]) * 3600 + Number(match[2]) * 60 + Number(match[3])) / 60) + 1 : null
}

export function formatShotMetric(value: number | null, digits = 0) {
  return value == null || !Number.isFinite(value) ? 'Unavailable' : value.toFixed(digits)
}
