import { test, after } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
const server=await createServer({server:{middlewareMode:true,hmr:false,ws:false},appType:'custom'})
after(()=>server.close())
const s=await server.ssrLoadModule('/src/features/opposition/state.ts')
test('opposition URLs preserve scope and use matching brief endpoints',()=>{
  const scope={team:'779',competition:'43',season:'106',side:'home'}
  const hash=s.oppositionHash(scope,[3869685])
  const parsed=s.readOpposition(hash)
  assert.deepEqual(parsed.scope,scope)
  assert.deepEqual(parsed.matches,[3869685])
  assert.match(s.oppositionPath(scope,[3869685],true),/^\/opposition\/779\/brief\?/)
  assert.equal(s.oppositionPath(scope,[]),null)
})
