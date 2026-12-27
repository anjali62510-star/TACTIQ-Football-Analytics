import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

const server = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' })
after(() => server.close())
const { originPoint, edgeWidth, edgePath, drawableEdges } = await server.ssrLoadModule('/src/features/passing/geometry.ts')
const { NetworkPitch } = await server.ssrLoadModule('/src/features/passing/NetworkPitch.tsx')

test('network geometry preserves coordinates and rejects invalid links', () => {
  assert.deepEqual(originPoint([0, 80]), [0, 80])
  for (const p of [null, [], [121, 0], [0, -1], [NaN, 4]]) assert.equal(originPoint(p), null)
  assert.equal(edgeWidth(0), 0)
  assert.equal(edgeWidth(-1), 0)
  assert.ok(edgeWidth(10) > edgeWidth(1))
  assert.equal(edgePath([1, 1], [1, 1]), null)
  assert.notEqual(edgePath([10, 10], [30, 10]), edgePath([30, 10], [10, 10]))
  const nodes = [{ player_id: 1, team_id: 5, average_pass_origin: [10, 10] },
    { player_id: 2, team_id: 5, average_pass_origin: [30, 10] },
    { player_id: 3, team_id: 5, average_pass_origin: null }]
  const edge = { team_id: 5, source_player_id: 1, recipient_player_id: 2, completed_passes: 3 }
  assert.equal(drawableEdges(nodes, [edge, { ...edge, completed_passes: 0 },
    { ...edge, recipient_player_id: 3 }, { ...edge, team_id: 6 }]).length, 1)
  const html = renderToStaticMarkup(createElement(NetworkPitch, {
    nodes, edges: [edge], homeId: 5, selected: 1, highlighted: [], onSelect() {},
  }))
  assert.match(html, /marker-end="url\(#network-arrow-home\)"/)
  assert.equal((html.match(/role="button"/g) || []).length, 2)
  assert.match(html, /aria-pressed="true"/)
})
