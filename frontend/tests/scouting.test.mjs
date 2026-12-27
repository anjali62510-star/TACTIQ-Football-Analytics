import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'

const server = await createServer({ optimizeDeps:{ noDiscovery:true, include:[] },
  server:{ middlewareMode:true, hmr:false, ws:false }, appType:'custom' })
after(() => server.close())
const state = await server.ssrLoadModule('/src/features/scouting/state.ts')
const { Distribution } = await server.ssrLoadModule('/src/features/scouting/ScoutingCharts.tsx')

test('scouting URLs preserve team, scope and selected matches', () => {
  const scope = { team:'779', competition:'43', season:'106', side:'home' }
  const hash = state.scoutingHash(scope,[3869685,3869519])
  const parsed = state.readScouting(hash)
  assert.deepEqual(parsed.scope,scope)
  assert.deepEqual(parsed.matches,[3869685,3869519])
  assert.equal(parsed.run,true)
  assert.match(state.analysisPath(scope,parsed.matches), /match_id=3869685&match_id=3869519/)
  assert.match(state.catalogPath(scope), /competition_id=43/)
  assert.equal(state.readScouting('#scouting?team=-1&match=bad').scope.team,'')
})

test('fingerprint charts retain zero and unavailable data', () => {
  assert.equal(state.metricText(null),'Unavailable')
  assert.equal(state.metricText(0),'0')
  const html = renderToStaticMarkup(createElement(Distribution,{ title:'Channels',counts:{ 'left to left':0,
    'right to right':5 },note:'Mapped passes' }))
  assert.match(html,/left to left/)
  assert.match(html,/right to right/)
  assert.match(html,/>0</)
  const empty = renderToStaticMarkup(createElement(Distribution,{ title:'Channels',counts:{},note:'Incomplete' }))
  assert.match(empty,/Unavailable/)
})
