import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'

const server = await createServer({ server:{ middlewareMode:true, hmr:false, ws:false }, appType:'custom' })
after(() => server.close())
const { InsightCard, evidenceValue, evidencePath, label } = await server.ssrLoadModule('/src/features/insights/TacticalInsights.tsx')

test('evidence formatting preserves zero and links to supporting analytics', () => {
  assert.equal(evidenceValue({ value:0, unit:'share' }), '0.0%')
  assert.equal(evidenceValue({ value:.6, unit:'share' }), '60.0%')
  assert.equal(evidenceValue({ value:8, unit:'%' }), '8.0%')
  assert.equal(evidencePath(12, 'network'), '/matches/12/passing-network')
  assert.equal(evidencePath(12, 'shot_map'), '/matches/12/shots')
  assert.equal(label('match_control'), 'Match control')
})

test('card exposes evidence, provenance and entity navigation', () => {
  const insight = { insight_id:'test', match_id:12, team_id:1, player_id:2, team_name:'Team', player_name:'Player',
    category:'player', title:'Test observation', explanation:'Test explanation', significance:'notable',
    rule_id:'test_rule', rule_version:'v1', sample_size:3, sample_unit:'shots', coverage_complete:true,
    limitations:['Event data only'], evidence:[{ metric:'shots', value:3, unit:'count', dataset:'shots',
      entity_id:2, period:1, event_ids:['event-test'], formula:null }] }
  const html = renderToStaticMarkup(createElement(InsightCard, { insight }))
  for (const text of ['Test observation', '#team/1', '#player/2', '<details', 'Inspect evidence', 'event-test',
    '/api/v1/matches/12/shots', 'Event data only', 'test_rule']) assert.ok(html.includes(text), text)
})

test('spatial evidence shows zone shares and incomplete coverage', () => {
  const insight = { insight_id:'spatial-test', match_id:12, team_id:1, player_id:null, team_name:'Team', player_name:null,
    category:'passing', title:'Channel observation', explanation:'Recorded attempts', significance:'notable',
    rule_id:'pass_channel_concentration', rule_version:'test', sample_size:10, sample_unit:'mapped passes',
    coverage_complete:false, coverage:{ mapped:10, attempts:11 }, methodology:'docs/methodology/tactical-insights.md',
    limitations:['Event data only'], evidence:[{ metric:'channel_attempts', value:4, unit:'count', dataset:'pass_map',
      entity_id:1, period:null, zone:'left to left', event_ids:[], formula:null }],
    distribution:[{ entity_id:1, zone:'left to left', count:4, completed:3, share:.4, denominator:10 }] }
  const html = renderToStaticMarkup(createElement(InsightCard, { insight }))
  for (const text of ['Spatial distribution','left to left','40.0%','3 completed','Rule inputs incomplete','upstream event completeness unknown',
    'Open source events','Methodology','<meter']) assert.ok(html.includes(text), text)
})