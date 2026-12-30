import { useEffect, useState } from 'react'
import { paths } from '../api/client'
import type { Competition, Page, Season } from '../api/client'
import { useResource } from '../api/useResource'
import { DataFreshness } from '../components/DataFreshness'
import { RequestState } from '../components/RequestState'
import { Button, PageHeader, Panel, SectionHeader, SelectField, StateMessage } from '../components/ui'
import { EntitySelector } from '../features/comparison/EntitySelector'
import { ComparisonResults } from '../features/comparison/ComparisonResults'
import { comparisonHash, comparisonPath, readComparison, validComparisonContext } from '../features/comparison/state'
import type { ComparisonResult, ComparisonState } from '../features/comparison/state'

export function ComparisonStudio() {
  const [parsed,setParsed] = useState(() => readComparison(window.location.hash))
  const [copyStatus,setCopyStatus] = useState('')
  const s = parsed.state
  useEffect(() => {
    const update = () => { setParsed(readComparison(window.location.hash)); setCopyStatus('') }
    window.addEventListener('hashchange',update)
    return () => window.removeEventListener('hashchange',update)
  }, [])
  const update = (patch: Partial<ComparisonState>) => {
    const hash = comparisonHash({ ...s,...patch })
    setParsed(readComparison(hash))
    setCopyStatus('')
    window.location.hash = hash
  }
  const competitions = useResource<Page<Competition>>(paths.competitions())
  const seasons = useResource<Page<Season>>(s.competition && /^\d+$/.test(s.competition) ? paths.seasons(Number(s.competition)) : null)
  const ready = !!(s.left && s.right && !parsed.issue)
  const result = useResource<ComparisonResult>(ready ? comparisonPath(s) : null)
  const copy = async () => {
    try { await navigator.clipboard.writeText(window.location.href); setCopyStatus('Link copied.') }
    catch { setCopyStatus('Copy the address from your browser to share this comparison.') }
  }
  return <>
    <PageHeader eyebrow="Analysis / Comparison workspace" title="Comparison Studio"
      description="Compare two source-backed teams or players within the same selected scope." />
    {ready && <DataFreshness status={result.status} fetchedAt={result.fetchedAt} onRefresh={result.refresh} />}
    <Panel className="compare-controls">
      <SectionHeader eyebrow="Selection" title="Build a comparison" />
      <div className="compare-modes" aria-label="Comparison mode">
        {(['team','player'] as const).map(mode => <button type="button" key={mode} aria-pressed={s.mode === mode}
          onClick={() => update({ mode,left:'',right:'' })}>{mode === 'team' ? 'Teams' : 'Players'}</button>)}
      </div>
      <div className="compare-pair">
        <EntitySelector key={s.mode + '-left'} mode={s.mode} label={'First ' + s.mode} value={s.left} onChange={left => update({ left })} />
        <EntitySelector key={s.mode + '-right'} mode={s.mode} label={'Second ' + s.mode} value={s.right} onChange={right => update({ right })} />
      </div>
      <SectionHeader title="Shared scope" description="These filters apply equally to both selections." />
      <div className="compare-filters">
        <SelectField label="Competition" value={s.competition} disabled={competitions.status !== 'success'}
          onChange={competition => update({ competition,season:'' })} options={[{ value:'',label:'All competitions' },
            ...(competitions.status === 'success' ? competitions.data.items.map(c => ({ value:String(c.competition_id),label:c.name || 'Competition ' + c.competition_id })) : [])]} />
        <SelectField label="Season" value={s.season} disabled={!s.competition || seasons.status !== 'success'}
          onChange={season => update({ season })} options={[{ value:'',label:'All seasons' },
            ...(seasons.status === 'success' ? seasons.data.items.map(c => ({ value:String(c.season_id),label:c.name || 'Season ' + c.season_id })) : [])]} />
        <label className="compare-field">From date <input type="date" value={s.from} onChange={e => update({ from:e.target.value })} /></label>
        <label className="compare-field">To date <input type="date" value={s.to} onChange={e => update({ to:e.target.value })} /></label>
        <label className="compare-field">Latest listed matches per entity <input type="number" min="1" max="200" placeholder="All matches"
          value={s.limit} onChange={e => update({ limit:e.target.value })} /></label>
      </div>
      {[competitions, ...(s.competition ? [seasons] : [])].map((r,i) => r.status === 'error' &&
        <RequestState key={i} status="error" message={r.message} retry={r.retry} />)}
      {parsed.issue && <p className="coverage-warning" role="alert">{parsed.issue}</p>}
      <div className="compare-actions"><Button onClick={() => { const h = '#compare'; setParsed(readComparison(h)); window.location.hash = h; setCopyStatus('') }}>Reset</Button>
        <Button variant="primary" onClick={copy} disabled={!ready}>Copy comparison link</Button>
        {copyStatus && <span role="status">{copyStatus}</span>}</div>
    </Panel>
    {!ready && !parsed.issue && <Panel><StateMessage kind="empty" title="Choose two entities">Select a team or player on each side to compare.</StateMessage></Panel>}
    {ready && result.status === 'loading' && <Panel><RequestState status="loading" retry={result.retry} /></Panel>}
    {ready && result.status === 'error' && <Panel><RequestState status="error" message={result.message} retry={result.retry} /></Panel>}
    {ready && result.status === 'success' && (validComparisonContext(result.data)
      ? <ComparisonResults data={result.data} />
      : <Panel><StateMessage kind="error" title="Comparison context unavailable">The response could not be validated.</StateMessage></Panel>)}
  </>
}
