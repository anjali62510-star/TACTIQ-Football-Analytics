import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'

const server = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' })
after(() => server.close())
const { paths } = await server.ssrLoadModule('/src/api/client.ts')
const { teamValue, chartWidth, teamScore } = await server.ssrLoadModule('/src/features/teams/types.ts')
const { TeamLink } = await server.ssrLoadModule('/src/features/teams/TeamLink.tsx')

test('team routes and filters use stable source IDs', () => {
  assert.equal(paths.teams({ q:'France', competition_id:43, season_id:106, limit:24, offset:0 }),
    '/teams?q=France&competition_id=43&season_id=106&limit=24&offset=0')
  assert.equal(paths.team(779), '/teams/779')
  assert.equal(paths.teamMatches(779, { side:'home', outcome:'draw', sort:'oldest' }),
    '/teams/779/matches?side=home&outcome=draw&sort=oldest')
  assert.match(renderToStaticMarkup(createElement(TeamLink, { id:779, name:'Argentina' })), /href="#team\/779"/)
})

test('chart scaling and score orientation preserve missing values', () => {
  assert.equal(chartWidth(null, 10), 0)
  assert.equal(chartWidth(5, 10), 50)
  assert.equal(chartWidth(5, 0), 0)
  assert.equal(teamValue(null), 'Unavailable')
  assert.equal(teamValue(0,2), '0.00')
  assert.equal(teamScore({ side:'away', home_score:3, away_score:2 }), '2 – 3')
  assert.equal(teamScore({ side:'home', home_score:null, away_score:0 }), 'Unavailable')
})
