import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

const server = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' })
after(() => server.close())
const { shotPosition, markerRadius, periodClock, formatShotMetric } = await server.ssrLoadModule('/src/features/shots/geometry.ts')
const { ShotPitch } = await server.ssrLoadModule('/src/features/shots/ShotPitch.tsx')

test('source coordinates and period clocks preserve boundaries and missing values', () => {
  assert.deepEqual(shotPosition([0, 80, 2]), [0, 80])
  assert.deepEqual(shotPosition([120, 0]), [120, 0])
  for (const point of [null, [], [121, 40], [10, -1], [NaN, 2], [2, Infinity]])
    assert.equal(shotPosition(point), null)
  assert.equal(periodClock('00:04:40.798'), 5)
  assert.equal(periodClock('00:00:00'), 1)
  assert.equal(periodClock(null), null)
  assert.equal(formatShotMetric(null, 2), 'Unavailable')
  assert.equal(formatShotMetric(0, 2), '0.00')
  assert.equal(formatShotMetric(NaN), 'Unavailable')
  assert.ok(markerRadius(1) > markerRadius(0.25))
  assert.equal(markerRadius(null), markerRadius(0))
})

test('pitch renders mapped categories and skips missing coordinates', () => {
  const records = ['goal', 'saved', 'blocked', 'off_target', 'unclassified'].map((category, i) => ({
    event_id: String(i), category, location: [90 + i, 30], xg: i ? null : 0.5,
    player_name: null, team_name: null, period: 1,
  }))
  records.push({ ...records[0], event_id: 'missing', location: null })
  const html = renderToStaticMarkup(createElement(ShotPitch, { records, selected: '0', onSelect() {} }))
  assert.equal((html.match(/role="button"/g) || []).length, 5)
  assert.match(html, /translate\(90 30\)/)
  assert.match(html, /aria-pressed="true"/)
  assert.match(html, /shot-marker--unknown/)
})
