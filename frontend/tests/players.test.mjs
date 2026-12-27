import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { renderToStaticMarkup } from 'react-dom/server'
import { createElement } from 'react'

const server = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' })
after(() => server.close())
const { paths } = await server.ssrLoadModule('/src/api/client.ts')
const { playerValue, playingTime, appearance } = await server.ssrLoadModule('/src/features/players/types.ts')
const { PlayerLink } = await server.ssrLoadModule('/src/features/players/PlayerLink.tsx')

test('player routes preserve filters and stable IDs', () => {
  assert.equal(paths.players({ q: 'Messi', team_id: 779, limit: 24, offset: 0 }), '/players?q=Messi&team_id=779&limit=24&offset=0')
  assert.equal(paths.player(10), '/players/10')
  assert.equal(paths.playerMatches(10, 10, 20), '/players/10/matches?limit=10&offset=20')
  assert.match(renderToStaticMarkup(createElement(PlayerLink, { id: 10, name: 'Player' })), /href="#player\/10"/)
  assert.doesNotMatch(renderToStaticMarkup(createElement(PlayerLink, { id: null, name: null })), /<a/)
})

test('unavailable values and participation remain explicit', () => {
  assert.equal(playerValue(null), 'Unavailable')
  assert.equal(playerValue(0), '0')
  assert.equal(playingTime(null), 'Unavailable')
  assert.equal(playingTime(0), '0.0 min')
  assert.equal(appearance({ started: false, substituted_on: false }), 'Listed only')
  assert.equal(appearance({ started: null, substituted_on: null }), 'Unavailable')
})
