import { test, after } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
const server=await createServer({server:{middlewareMode:true,hmr:false,ws:false},appType:'custom'})
after(()=>server.close())
const state=await server.ssrLoadModule('/src/features/workspace/state.ts')
const matches=await server.ssrLoadModule('/src/features/matches/discovery.ts')
const {GlobalSearch}=await server.ssrLoadModule('/src/features/workspace/GlobalSearch.tsx')
test('workspace scope and profile links retain source IDs',()=>{
  const scope={competition:43,season:106}
  assert.deepEqual(state.readWorkspace(state.workspaceHash(scope)),scope)
  assert.deepEqual(state.readWorkspace('#overview?competition=-1&season=106'),{competition:null,season:null})
  assert.equal(state.teamWorkflow('opposition',779,scope),'#opposition?team=779&competition=43&season=106')
  assert.equal(state.playerWorkflow(5503,scope,779),'#player-scouting/5503?team=779&competition=43&season=106')
  assert.equal(state.briefHash(3869685),'#brief?match=3869685')
})
test('match discovery URL preserves filters and rejects invalid IDs',()=>{
  const f={...matches.defaultFilters,competition:'43',season:'106',team:'779',result:'home'}
  assert.deepEqual(matches.readDiscovery(matches.discoveryHash(f)),f)
  assert.equal(matches.readDiscovery('#matches?competition=bad&season=106').season,'')
})
test('global search exposes an accessible combobox',()=>{
  const html=renderToStaticMarkup(createElement(GlobalSearch))
  assert.match(html,/role="combobox"/)
  assert.match(html,/Search TACTIQ/)
  assert.match(html,/aria-expanded="false"/)
})
