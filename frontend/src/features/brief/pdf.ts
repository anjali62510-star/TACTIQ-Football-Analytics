import { jsPDF } from 'jspdf'
import { autoTable } from 'jspdf-autotable'
import type { BriefView } from './types'

// Built-in PDF fonts support Latin text. Normalize punctuation and unsupported glyphs.
function pdfText(text: string) {
  return text.replace(/[–—]/g, '-').replace(/[’]/g, "'").replace(/[“”]/g, '"')
    .replace(/·/g, ' / ').replace(/…/g, '...').replace(/[^\x20-\x7E\xA0-\xFF]/g, '?')
}

export function createBriefPdf(view: BriefView, documentTitle = 'Intelligence Brief') {
  const doc = new jsPDF({ unit:'mm', format:'a4', compress:true })
  let y = 20
  const margin = 16
  function block(title: string, rows: string[]) {
    if (!rows.length) return
    autoTable(doc, { startY:y, margin:{ left:margin, right:margin, top:20, bottom:20 },
      head:[[pdfText(title)]], body:rows.map(r => [pdfText(r)]), theme:'plain',
      styles:{ fontSize:9, cellPadding:2, overflow:'linebreak', textColor:[35,48,65] },
      headStyles:{ fillColor:[230,240,249], textColor:[23,40,63], fontSize:11 },
      rowPageBreak:'auto' })
    y = (doc as jsPDF & { lastAutoTable: { finalY:number } }).lastAutoTable.finalY + 6
  }
  block('TACTIQ / ' + documentTitle, [view.title, view.score, view.context, view.provenance])
  for (const section of view.sections) {
    block(section.title, section.paragraphs)
    for (const table of section.tables) {
      if (!table.rows.length) continue
      autoTable(doc, { startY:y, margin:{ left:margin, right:margin, top:20, bottom:20 },
        head:[table.headers.map(pdfText)], body:table.rows.map(r => r.map(pdfText)),
        styles:{ fontSize:8, cellPadding:2, overflow:'linebreak' },
        headStyles:{ fillColor:[36,68,99], textColor:[255,255,255] }, rowPageBreak:'auto' })
      y = (doc as jsPDF & { lastAutoTable: { finalY:number } }).lastAutoTable.finalY + 6
    }
    for (const finding of section.findings) block(finding.title, finding.lines)
  }
  const count = doc.getNumberOfPages()
  for (let page = 1; page <= count; page++) {
    doc.setPage(page); doc.setFontSize(8); doc.setTextColor(95,110,130)
    doc.text('TACTIQ / Football Intelligence', margin, 12)
    doc.text('Page ' + page + ' of ' + count, 194, 287, { align:'right' })
  }
  return doc
}

export async function downloadBrief(view: BriefView, matchId: number) {
  const doc = createBriefPdf(view)
  doc.save('TACTIQ-brief-' + matchId + '.pdf')
}
