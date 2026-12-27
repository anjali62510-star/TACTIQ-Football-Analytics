import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'

const server = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' })
after(() => server.close())
const { getJson, ApiError, paths } = await server.ssrLoadModule('/src/api/client.ts')
const { metricValue } = await server.ssrLoadModule('/src/pages/MatchCenter.tsx')

test('query paths preserve filters and omit absent values', () => {
  assert.equal(paths.matches({ competition_id: 43, season_id: 106, limit: 12, offset: 0 }),
    '/matches?competition_id=43&season_id=106&limit=12&offset=0')
})

test('client handles success, API errors and unavailable service', async () => {
  const original = globalThis.fetch
  try {
    globalThis.fetch = async () => new Response(JSON.stringify({ status: 'ok' }), { status: 200 })
    assert.deepEqual(await getJson('/health'), { status: 'ok' })
    globalThis.fetch = async () => new Response(JSON.stringify({ error: { message: 'Match not found.' } }), { status: 404 })
    await assert.rejects(getJson('/matches/1'), e => e instanceof ApiError && e.status === 404 && e.message === 'Match not found.')
    globalThis.fetch = async () => { throw new TypeError('offline') }
    await assert.rejects(getJson('/health'), e => e instanceof ApiError && e.status === 0)
  } finally { globalThis.fetch = original }
})

test('metric formatting distinguishes null from zero', () => {
  assert.equal(metricValue({ xg: null }, 'xg', 2), 'Unavailable')
  assert.equal(metricValue({ xg: 0 }, 'xg', 2), '0.00')
  assert.equal(metricValue({ pass_completion_pct: null }, 'pass_completion_pct', 1, '%'), 'Unavailable')
})
