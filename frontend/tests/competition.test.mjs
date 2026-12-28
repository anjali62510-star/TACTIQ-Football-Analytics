import { test, after } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
const server=await createServer({server:{middlewareMode:true,hmr:false,ws:false},appType:'custom'})
after(()=>server.close())
const s=await server.ssrLoadModule('/src/features/competition/state.ts')
test('competition URLs preserve scope and validate tab and IDs',()=>{
  const scope={competition:43,season:106,tab:'trends'}
  assert.deepEqual(s.readCompetition(s.competitionHash(scope)),scope)
  assert.deepEqual(s.readCompetition('#competition-intelligence?competition=-1&tab=bad'),
    {competition:null,season:null,tab:'overview'})
  assert.match(s.competitionPath(scope,'/leaderboards',{kind:'player',limit:20}),/season_id=106/)
  assert.equal(s.value(null),'Unavailable')
  assert.equal(s.value(0),'0')
})
