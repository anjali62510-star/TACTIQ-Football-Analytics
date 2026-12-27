import type { EventCategory, TimelineEvent } from './types'
import { periodLabels } from './types'

const starts: Record<number, [number, number]> = { 1: [0, 45], 2: [45, 45], 3: [90, 15], 4: [105, 15] }

export function matchClock(period: number, elapsed: number | null) {
  if (period === 5) return { label: 'SO', minute: null }
  const base = starts[period]
  if (!base || elapsed == null || !Number.isFinite(elapsed) || elapsed < 0) return { label: 'Unavailable', minute: null }
  const local = Math.floor(elapsed / 60000) + 1
  return { label: local > base[1] ? `${base[0] + base[1]}+${local - base[1]}′` : `${base[0] + local}′`,
    minute: base[0] + local }
}
export function periodName(period: number) { return periodLabels[period] || 'Period ' + period }

export function orderEvents(events: readonly TimelineEvent[]) {
  return [...new Map(events.map(e => [e.event_id, e])).values()].sort((a, b) =>
    a.period - b.period || (a.elapsed_ms ?? Infinity) - (b.elapsed_ms ?? Infinity) ||
    a.event_index - b.event_index || a.event_id.localeCompare(b.event_id))
}

export interface TimelineFilters {
  team: string; category: EventCategory | ''; period: string; from: string; to: string
}
export const defaultTimelineFilters: TimelineFilters = { team: '', category: '', period: 'play', from: '', to: '' }

export function filterEvents(events: readonly TimelineEvent[], f: TimelineFilters) {
  return events.filter(e => {
    const minute = matchClock(e.period, e.elapsed_ms).minute
    return (!f.team || String(e.team_id) === f.team) && (!f.category || e.category === f.category) &&
      (f.period === 'all' || (f.period === 'play' ? e.period >= 1 && e.period <= 4 : String(e.period) === f.period)) &&
      (!f.from || (minute !== null && minute >= Number(f.from))) &&
      (!f.to || (minute !== null && minute <= Number(f.to)))
  })
}

export function sourceLabel(value: unknown): string | null {
  if (typeof value === 'string') return value || null
  if (value && typeof value === 'object' && 'name' in value && typeof value.name === 'string') return value.name
  return null
}

export async function loadTimelinePages<T extends { event_id: string }>(
  getPage: (offset: number) => Promise<{ items: T[]; total: number }>,
): Promise<T[]> {
  const items: T[] = []
  let offset = 0, total: number | null = null
  while (true) {
    const page = await getPage(offset)
    total ??= page.total
    if (page.total !== total) throw new Error('The timeline changed while loading. Retry.')
    items.push(...page.items)
    offset += page.items.length
    if (offset >= total) break
    if (!page.items.length) throw new Error('The timeline changed while loading. Retry.')
  }
  const unique = [...new Map(items.map(e => [e.event_id, e])).values()]
  if (unique.length !== total) throw new Error('Duplicate timeline pages detected. Retry.')
  return unique
}
