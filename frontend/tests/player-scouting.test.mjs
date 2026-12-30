import { test, after } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
const server = await createServer({server:{middlewareMode:true,hmr:false,ws:false},appType:'custom'})
after(() => server.close())
const s = await server.ssrLoadModule('/src/features/playerScouting/state.ts')

test('scouting URLs preserve filters, player and match identity', () => {
  const filters = {...s.defaults,q:'Messi',team:'779',sort:'goals',order:'desc',offset:24}
  assert.deepEqual(s.readFilters(s.directoryHash(filters)), filters)
  const hash = s.playerHash(123,filters,[3869685,3869519])
  const parsed = s.readPlayerHash(hash)
  assert.equal(parsed.id,123)
  assert.deepEqual(parsed.matches,[3869685,3869519])
  assert.equal(parsed.filters.team,'779')
  assert.match(s.reportPath(parsed.id,filters,parsed.matches),/match_id=3869685&match_id=3869519/)
  assert.match(s.directoryPath(filters),/min_appearances=1/)
})

test('unknown metrics and invalid URL sorting stay explicit', () => {
  assert.equal(s.value(null),'Unavailable')
  assert.equal(s.value(0),'0')
  assert.equal(s.readFilters('#player-scouting?sort=quality&offset=-1').sort,'name')
  assert.equal(s.readFilters('#player-scouting?offset=-1').offset,0)
})
