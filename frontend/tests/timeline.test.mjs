import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'

const server = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' })
after(() => server.close())
const { matchClock, periodName, orderEvents, filterEvents, defaultTimelineFilters, loadTimelinePages, sourceLabel } =
  await server.ssrLoadModule('/src/features/timeline/timeline.ts')

test('period clocks distinguish stoppage, extra time and shootouts', () => {
  assert.deepEqual(matchClock(1, 45 * 60000), { label: '45+1′', minute: 46 })
  assert.deepEqual(matchClock(2, 49 * 60000), { label: '90+5′', minute: 95 })
  assert.equal(matchClock(3, 0).label, '91′')
  assert.equal(matchClock(4, 15 * 60000).label, '120+1′')
  assert.deepEqual(matchClock(5, 1000), { label: 'SO', minute: null })
  assert.equal(matchClock(8, null).label, 'Unavailable')
  assert.equal(periodName(3), 'Extra time · first half')
  assert.equal(sourceLabel(null), null)
  assert.equal(sourceLabel({ name: 'Goal' }), 'Goal')
})

const events = [
  { event_id: 'c', event_index: 3, period: 2, elapsed_ms: 60000, team_id: 2, category: 'goal' },
  { event_id: 'b', event_index: 2, period: 1, elapsed_ms: 2700000, team_id: 1, category: 'foul' },
  { event_id: 'a', event_index: 1, period: 1, elapsed_ms: 2700000, team_id: 1, category: 'goal' },
  { event_id: 'd', event_index: 4, period: 5, elapsed_ms: 0, team_id: 2, category: 'goal' },
]
test('ordering and combined filters preserve source IDs and period boundaries', () => {
  assert.deepEqual(orderEvents([...events, events[0]]).map(e => e.event_id), ['a', 'b', 'c', 'd'])
  assert.deepEqual(filterEvents(orderEvents(events), { ...defaultTimelineFilters, team: '1', category: 'goal', from: '46', to: '46' })
    .map(e => e.event_id), ['a'])
  assert.deepEqual(filterEvents(events, { ...defaultTimelineFilters, period: '5' }).map(e => e.event_id), ['d'])
  assert.equal(filterEvents(events, { ...defaultTimelineFilters, period: 'all', from: '1' }).length, 3)
})

test('pagination rejects duplicate, changing and stalled pages', async () => {
  const pages = await loadTimelinePages(async offset => ({ items: events.slice(offset, offset + 2), total: 4 }))
  assert.equal(pages.length, 4)
  await assert.rejects(loadTimelinePages(async () => ({ items: [events[0]], total: 2 })), /Duplicate/)
  await assert.rejects(loadTimelinePages(async offset => ({ items: offset ? [] : [events[0]], total: 2 })), /changed/)
  await assert.rejects(loadTimelinePages(async offset => ({ items: [events[0]], total: offset ? 3 : 2 })), /changed/)
})
