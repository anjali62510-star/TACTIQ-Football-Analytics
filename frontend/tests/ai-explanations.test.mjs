import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'

const server = await createServer({ server:{ middlewareMode:true, hmr:false, ws:false }, appType:'custom' })
after(() => server.close())
const { AIExplanation, ExplanationContent } = await server.ssrLoadModule('/src/features/insights/AIExplanation.tsx')

test('AI action is on demand and generated sections remain separate', () => {
  const action = renderToStaticMarkup(createElement(AIExplanation, { matchId:12, insightId:'test' }))
  assert.match(action, /Explain with AI/)
  assert.doesNotMatch(action, /Numerical evidence/)
  const html = renderToStaticMarkup(createElement(ExplanationContent, { explanation:{
    insight_id:'test', summary:'Observation', evidence_explanation:'Shots = 5',
    tactical_interpretation:'This may reflect variation.', limitations:['Event data only'],
    confidence_label:'Limited', provider:'test', model:'test-model', generated_at:'2026-01-01T00:00:00Z'
  } }))
  for (const value of ['Numerical evidence', 'Shots = 5', 'Possible tactical interpretation',
    'Limitations', 'Event data only', 'Evidence confidence · Limited', 'test-model']) assert.ok(html.includes(value), value)
})
