import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { pdfContent } from './pdf-inspection.mjs'

const server = await createServer({ optimizeDeps:{ noDiscovery:true, include:[] }, server:{ middlewareMode:true, hmr:false, ws:false }, appType:'custom' })
after(() => server.close())
const { briefView } = await server.ssrLoadModule('/src/features/brief/view.ts')
const { createBriefPdf } = await server.ssrLoadModule('/src/features/brief/pdf.ts')

const report = {
  match:{ match_id:12, home_team_id:1, away_team_id:2, home_team_name:'Home', away_team_name:'Away',
    home_score:0, away_score:null, competition_name:'Cup', season_name:null, date:null },
  source:{ source_revision:'rev', snapshot_fingerprint:'fingerprint' }, report_version:'v1',
  sections:[
    { id:'statistics', title:'Match statistics', paragraphs:['Source score'],
      tables:[{ headers:['Metric','Home','Away'], rows:[['xG','0.00','Unavailable']] }], insights:[] },
    { id:'ai', title:'AI explanations', paragraphs:['Optional'], tables:[], insights:[{ insight_id:'abc', title:'Finding' }] },
    { id:'methodology', title:'Methodology', paragraphs:['Excluded marker'], tables:[], insights:[] }
  ]
}

test('selected sections and missing values match the PDF content', () => {
  const view = briefView(report, new Set(['statistics','ai']), {})
  assert.equal(view.score, 'Score unavailable')
  assert.deepEqual(view.sections.map(s => s.id), ['statistics','ai'])
  assert.equal(view.sections[1].findings[0].lines[0], 'No AI explanation generated.')
  const doc = createBriefPdf(view)
  const { raw, text } = pdfContent(doc.output('arraybuffer'))
  assert.ok(raw.startsWith('%PDF-'))
  for (const marker of ['TACTIQ', 'Home vs Away', 'Match statistics', 'Unavailable', '0.00',
    'No AI explanation generated.', 'Page 1 of']) assert.ok(text.includes(marker), marker)
  assert.ok(!text.includes('Excluded marker'))
})

test('long evidence paginates and includes generated interpretation', () => {
  const view = briefView(report, new Set(['ai']), { abc:{ summary:'Summary', evidence_explanation:'Evidence 5',
    tactical_interpretation:'Possible pattern', limitations:['Event only'], confidence_label:'Limited',
    provider:'test', model:'test-model', generated_at:'2026-01-01' } })
  view.sections[0].findings[0].lines.push(...Array.from({length:150}, (_, i) => 'Evidence row ' + i))
  const doc = createBriefPdf(view)
  const { text } = pdfContent(doc.output('arraybuffer'))
  assert.ok(doc.getNumberOfPages() > 1)
  for (const marker of ['Possible tactical interpretation', 'Possible pattern', 'Evidence row 149',
    'Page ' + doc.getNumberOfPages() + ' of ' + doc.getNumberOfPages()]) assert.ok(text.includes(marker), marker)
})
