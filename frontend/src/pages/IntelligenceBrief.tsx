import { useState } from 'react'
import { positiveId } from '../features/workspace/state'
import { useMatchArchive } from '../features/matches/useMatchArchive'
import { useResource } from '../api/useResource'
import { Button, PageHeader, Panel, SelectField, StateMessage } from '../components/ui'
import { RequestState } from '../components/RequestState'
import { briefSections } from '../features/brief/types'
import type { Brief, SectionId } from '../features/brief/types'
import { BriefDocument } from '../features/brief/BriefDocument'
import '../features/brief/brief.css'

export function IntelligenceBrief() {
  const archive = useMatchArchive(true)
  const [match, setMatch] = useState(() => String(positiveId(new URLSearchParams(window.location.hash.split('?')[1] || '').get('match')) || ''))
  const [requested, setRequested] = useState<number | null>(null)
  const [generation, setGeneration] = useState(0)
  const [selected, setSelected] = useState<Set<SectionId>>(() => new Set(briefSections.map(([id]) => id)))
  const report = useResource<Brief>(requested ? '/matches/' + requested + '/intelligence-brief' : null)
  function generate() {
    if (!match || !selected.size) return
    setRequested(Number(match))
    setGeneration(g => g + 1)
    if (requested === Number(match)) report.retry()
  }
  function toggle(id: SectionId) {
    setSelected(current => {
      const next = new Set(current)
      if (next.has(id)) next.delete(id); else next.add(id)
      return next
    })
  }
  return <>
    <PageHeader eyebrow="Analysis / Match reporting" title="Intelligence Brief"
      description="Build a source-backed match report with configurable analysis and export." />
    <Panel className="brief-controls">
      <SelectField label="Report match" value={match} disabled={archive.status !== 'success'}
        onChange={v => { setMatch(v); setRequested(null) }} options={[
          { value:'', label:'Select a match' }, ...(archive.status === 'success' ? archive.data.map(m => ({
            value:String(m.match_id), label:(m.home_team_name || 'Team ' + m.home_team_id) + ' vs ' +
              (m.away_team_name || 'Team ' + m.away_team_id) + ' · ' + (m.date || m.match_id)
          })) : [])
        ]} />
      {archive.status === 'loading' && <RequestState status="loading" retry={archive.retry} />}
      {archive.status === 'error' && <RequestState status="error" message={archive.message} retry={archive.retry} />}
      {archive.status === 'success' && !archive.data.length && <StateMessage kind="empty" title="No imported matches">
        Import a source-backed match before generating a brief.</StateMessage>}
      <fieldset><legend>Report sections</legend><div className="brief-options">
        {briefSections.map(([id, label]) => <label key={id}><input type="checkbox" checked={selected.has(id)}
          onChange={() => toggle(id)} />{label}</label>)}
      </div></fieldset>
      <div className="brief-actions"><Button variant="primary" disabled={!match || !selected.size} onClick={generate}>
        {requested ? 'Refresh report' : 'Generate report'}</Button></div>
    </Panel>
    {requested && report.status === 'loading' && <Panel><RequestState status="loading" retry={report.retry} /></Panel>}
    {requested && report.status === 'error' && <Panel><RequestState status="error" message={report.message} retry={report.retry} /></Panel>}
    {requested && report.status === 'success' && report.data.match.match_id === requested &&
      <BriefDocument key={requested + ':' + generation} report={report.data} selected={selected} />}
    {!requested && <Panel><StateMessage kind="empty" title="Choose a match">
      Select an imported match and generate its intelligence brief.</StateMessage></Panel>}
  </>
}
