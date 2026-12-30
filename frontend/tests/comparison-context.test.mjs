import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
const server = await createServer({ server:{ middlewareMode:true, hmr:false, ws:false }, appType:'custom' })
after(() => server.close())
const { validSampleContext, validQuality, validExposure } =
  await server.ssrLoadModule('/src/features/comparison/types.ts')

test('sample context rejects malformed values and preserves unknown venues', () => {
  const context = { selected_matches:2, context_matches:2, unknown_appearances:0, home:1, away:0,
    unknown_venue:1, unknown_opponents:0, event_coverage:'unverified', opponents:[{id:3,name:null,matches:2}], dates:[], undated:2, missing_provenance:0 }
  assert.equal(validSampleContext(context), true)
  assert.equal(validSampleContext({...context, opponents:[{id:'3'}]}), false)
  assert.equal(validSampleContext(null), false)
})
test('exposure accepts unavailable rates and rejects non-finite rates', () => {
  const exposure = { selected_matches:1, confirmed_appearances:1, unknown_appearances:0,
    timed_appearances:0, estimated_seconds:null, time_complete:false, per_90:{goals:null} }
  assert.equal(validExposure(exposure), true)
  assert.equal(validExposure({...exposure, per_90:{goals:Infinity}}), false)
})
test('quality requires explicit descriptive scope and warnings', () => {
  assert.equal(validQuality({status:'incomplete', shared_opponent_ids:[], warnings:[{code:'missing_time',message:'Unavailable'}],
    opponent_adjusted:false}), true)
  assert.equal(validQuality({status:'scientifically_reliable'}), false)
})
