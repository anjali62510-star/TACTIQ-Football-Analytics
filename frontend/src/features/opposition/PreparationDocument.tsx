import { useState } from 'react'
import { useResource } from '../../api/useResource'
import { Button, DataTable } from '../../components/ui'
import { RequestState } from '../../components/RequestState'
import type { BriefView } from '../brief/types'

export function PreparationDocument({ path }: { path:string|null }) {
  const report=useResource<BriefView>(path)
  const [error,setError]=useState('')
  const [exporting,setExporting]=useState(false)
  if (!path) return null
  if (report.status === 'loading') return <RequestState status="loading" retry={report.retry} />
  if (report.status === 'error') return <RequestState status="error" message={report.message} retry={report.retry} />
  const view=report.data
  async function download() {
    setExporting(true); setError('')
    try {
      const { createBriefPdf }=await import('../brief/pdf')
      createBriefPdf(view,'Match Preparation Brief').save('TACTIQ-match-preparation.pdf')
    } catch { setError('PDF export failed. Please retry.') }
    finally { setExporting(false) }
  }
  return <>
    <div className="brief-actions opposition-actions">
      <Button onClick={() => window.print()}>Print preparation brief</Button>
      <Button variant="primary" disabled={exporting} onClick={download}>{exporting ? 'Exporting…' : 'Download preparation PDF'}</Button>
      {error && <p role="alert">{error}</p>}
    </div>
    <article className="brief-document" aria-label="Match preparation brief">
      <header className="brief-cover"><div className="eyebrow">TACTIQ / Match Preparation Brief</div>
        <h2>{view.title}</h2><div className="brief-score">{view.score}</div>
        <p>{view.context}</p><p className="brief-provenance">{view.provenance}</p></header>
      {view.sections.map(s => <section className="brief-section" key={s.id}><h3>{s.title}</h3>
        {s.paragraphs.map((p,i) => <p key={i}>{p}</p>)}
        {s.tables.map((t,i) => <DataTable key={i} caption={s.title} headings={t.headers} rows={t.rows} />)}
        {s.findings.map(f => <div className="brief-finding" key={f.id}><h4>{f.title}</h4>
          <ul>{f.lines.map((l,i) => <li key={i}>{l}</li>)}</ul></div>)}
      </section>)}
    </article>
  </>
}
