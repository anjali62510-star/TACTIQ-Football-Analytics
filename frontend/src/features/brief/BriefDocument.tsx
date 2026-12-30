import { useEffect, useRef, useState } from 'react'
import { postJson } from '../../api/client'
import { Button, DataTable } from '../../components/ui'
import type { Explanation } from '../insights/AIExplanation'
import { briefView } from './view'
import type { Brief, SectionId } from './types'

interface ExplanationResponse { status: 'generated' | 'insufficient_evidence'; explanation: Explanation | null; message: string | null }

export function BriefDocument({ report, selected }: { report: Brief; selected: ReadonlySet<SectionId> }) {
  const [explanations, setExplanations] = useState<Record<string, Explanation>>({})
  const [pending, setPending] = useState<Set<string>>(new Set())
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState('')
  const controllers = useRef(new Set<AbortController>())
  useEffect(() => {
    const active = controllers.current
    return () => { active.forEach(c => c.abort()); active.clear() }
  }, [])
  const view = briefView(report, selected, explanations)
  async function explain(id: string) {
    const controller = new AbortController()
    controllers.current.add(controller)
    setPending(p => new Set(p).add(id))
    setErrors(e => { const next = { ...e }; delete next[id]; return next })
    try {
      const result = await postJson<ExplanationResponse>('/matches/' + report.match.match_id + '/insights/' + id + '/explanation', controller.signal)
      if (controller.signal.aborted) return
      if (result.status === 'generated' && result.explanation?.insight_id === id) {
        const explanation = result.explanation
        setExplanations(e => ({ ...e, [id]: explanation }))
      } else setErrors(e => ({ ...e, [id]:result.message || 'Insufficient evidence.' }))
    } catch (error) {
      if (!controller.signal.aborted) setErrors(e => ({ ...e, [id]:error instanceof Error ? error.message : 'AI unavailable.' }))
    } finally {
      controllers.current.delete(controller)
      if (!controller.signal.aborted) setPending(p => { const next = new Set(p); next.delete(id); return next })
    }
  }
  async function exportPdf() {
    setExporting(true); setExportError('')
    try {
      const { downloadBrief } = await import('./pdf')
      await downloadBrief(view, report.match.match_id)
    } catch { setExportError('PDF export failed. Please retry.') }
    finally { setExporting(false) }
  }
  return <>
    <div className="brief-actions" style={{ marginTop:'1rem' }}>
      <Button onClick={() => window.print()} disabled={!view.sections.length}>Print report</Button>
      <Button variant="primary" onClick={exportPdf} disabled={exporting || !view.sections.length}>
        {exporting ? 'Exporting…' : 'Download PDF'}</Button>
      {exportError && <p role="alert">{exportError}</p>}
    </div>
    <article className="brief-document" aria-label="Intelligence report">
      <header className="brief-cover"><div className="eyebrow">TACTIQ / Intelligence Brief</div>
        <h2>{view.title}</h2><div className="brief-score">{view.score}</div><p>{view.context}</p>
        <p className="brief-source-label">StatsBomb Open Data · Match {report.match.match_id}</p>
        <details className="brief-source-details"><summary>Source details</summary>
          <p className="brief-provenance">{view.provenance}</p></details>
        <p className="brief-provenance-print">{view.provenance}</p></header>
      {view.sections.map(section => <section className="brief-section" key={section.id}>
        <h3>{section.title}</h3>
        {section.paragraphs.map((p, index) => <p key={index}>{p}</p>)}
        {section.tables.map((t, index) => <DataTable key={index} headings={t.headers} rows={t.rows} caption={section.title} />)}
        {section.findings.map(f => <div className="brief-finding" key={f.id}>
          <h4>{f.title}</h4><ul>{f.lines.map((line, index) => <li key={index}>{line}</li>)}</ul>
          {section.id === 'ai' && !explanations[f.id] && <div className="brief-ai-action">
            <Button disabled={pending.has(f.id)} onClick={() => explain(f.id)}>
              {pending.has(f.id) ? 'Preparing explanation…' : errors[f.id] ? 'Retry explanation' : 'Explain with AI'}</Button>
            {errors[f.id] && <p role="alert">{errors[f.id]}</p>}</div>}
        </div>)}
      </section>)}
    </article>
  </>
}
