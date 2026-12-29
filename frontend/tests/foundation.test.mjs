import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'

const server = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' })
after(() => server.close())
const { Foundation } = await server.ssrLoadModule('/src/pages/Foundation.tsx')
const { AppShell } = await server.ssrLoadModule('/src/components/AppShell.tsx')
const { navigation } = await server.ssrLoadModule('/src/navigation.ts')
const { DataTable, StateMessage } = await server.ssrLoadModule('/src/components/ui.tsx')

test('foundation labels design-only content and exposes preview controls', () => {
  const html = renderToStaticMarkup(createElement(Foundation))
  for (const label of ['Design system', 'Color palette', 'Type hierarchy', 'Design-only',
    'Search sample fields', 'Availability', 'tablist', 'tabpanel', 'Loading', 'Error']) {
    assert.ok(html.toLowerCase().includes(label.toLowerCase()), label)
  }
  assert.match(html, /aria-selected="true"/)
  assert.match(html, /<caption/)
})

test('shell has a single active navigation destination and a skip link', () => {
  const html = renderToStaticMarkup(createElement(AppShell, { page: 'foundation' }, 'Content'))
  assert.equal((html.match(/aria-current="page"/g) || []).length, 1)
  assert.match(html, /Skip to content/)
  assert.match(html, /aria-label="Main navigation"/)
  assert.equal(new Set(navigation.map(item => item.id)).size, navigation.length)
  assert.equal(navigation.length, 13)
  assert.ok(!navigation.some(item => item.id === 'lab'))
  assert.ok(navigation.some(item => item.id === 'competition-intelligence'))
  assert.ok(navigation.some(item => item.id === 'opposition'))
  assert.ok(navigation.some(item => item.id === 'player-scouting' && item.label === 'Player Scouting'))
  assert.ok(navigation.some(item => item.id === 'scouting' && item.label === 'Scouting Intelligence'))
  const scouting = renderToStaticMarkup(createElement(AppShell, { page: 'scouting' }, 'Content'))
  assert.equal((scouting.match(/aria-current="page"/g) || []).length, 1)
})

test('shared table and feedback use semantic labels', () => {
  const table = renderToStaticMarkup(createElement(DataTable, {
    headings: ['Field'], rows: [['Location']], caption: 'Example fields',
  }))
  assert.match(table, /<caption/)
  assert.match(table, /scope="col"/)
  const state = renderToStaticMarkup(createElement(StateMessage, { kind: 'empty', title: 'No records' }, 'Try a filter'))
  assert.match(state, /No records/)
})
