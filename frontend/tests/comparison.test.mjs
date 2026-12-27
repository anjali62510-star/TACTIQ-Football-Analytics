import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'

const server = await createServer({ server:{ middlewareMode:true, hmr:false, ws:false }, appType:'custom' })
after(() => server.close())
const { emptyComparison, comparisonHash, readComparison, comparisonPath, metricValue, barPercent } =
  await server.ssrLoadModule('/src/features/comparison/state.ts')

test('shareable comparisons round-trip all scope and selection fields', () => {
  const state = { ...emptyComparison(), mode:'player', left:'5503', right:'3009', competition:'43', season:'106',
    from:'2022-11-01', to:'2022-12-31', limit:'3' }
  assert.deepEqual(readComparison(comparisonHash(state)), { state, issue:null })
  const url = new URL(comparisonPath(state), 'http://localhost')
  assert.equal(url.searchParams.get('left_id'), '5503')
  assert.equal(url.searchParams.get('sample_limit'), '3')
  assert.equal(url.searchParams.get('date_to'), '2022-12-31')
})
test('invalid selection and incompatible date windows are explicit', () => {
  for (const hash of ['#compare?mode=other', '#compare?left=1&right=1', '#compare?left=NaN',
    '#compare?limit=201', '#compare?from=2022-12-31&to=2022-01-01', '#compare?from=2022-02-31'])
    assert.ok(readComparison(hash).issue, hash)
  assert.equal(readComparison('#compare').issue, null)
})
test('chart scales preserve zero and unavailable values', () => {
  assert.equal(metricValue(null), 'Unavailable')
  assert.equal(metricValue(0, 1, '%'), '0.0%')
  assert.equal(barPercent(null, 4), 0)
  assert.equal(barPercent(2, 4), 50)
  assert.equal(barPercent(0, 0), 0)
})
