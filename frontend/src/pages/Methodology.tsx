import { useState } from 'react'
import { useResource } from '../api/useResource'
import { RequestState } from '../components/RequestState'
import { Icon } from '../components/Icon'
import { PageHeader, Panel, SearchInput, SectionHeader, StateMessage } from '../components/ui'

interface MethodologyData { version:string; metrics:{id:string;version:string;definition:string;limitations:string;document:string}[] }
function metricTitle(id: string) {
  const labels: Record<string, string> = {
    xg: 'Expected goals (xG)', shot_accuracy_pct: 'Shot accuracy (%)',
    pass_completion_pct: 'Pass completion (%)',
  }
  return labels[id] || id.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase())
}
export function Methodology() {
  const result=useResource<MethodologyData>('/methodology')
  const [search,setSearch]=useState('')
  const query=search.trim().toLowerCase()
  const metrics=result.status==='success' ? result.data.metrics.filter(m=>
    [m.id,m.definition,m.limitations].some(v=>v.toLowerCase().includes(query))) : []
  return <>
    <PageHeader eyebrow="Reference workspace" title="Methodology" description="Definitions and limitations for source-backed metrics." />
    <Panel><SectionHeader eyebrow="Reference library" title="Metric definitions"
      description="Search the definitions and expand a metric to inspect its calculation and limitations." />
      {result.status==='loading'?<RequestState status="loading" retry={result.retry} />:
       result.status==='error'?<RequestState status="error" message={result.message} retry={result.retry} />:<>
       <div className="definition-search"><SearchInput label="Search metric definitions" value={search}
         onChange={setSearch} placeholder="Metric, formula or limitation" />
         <span role="status">{metrics.length} of {result.data.metrics.length} definitions</span></div>
       {!metrics.length?<StateMessage kind="empty" title="No matching definitions">Try a different search.</StateMessage>:
        <div className="definition-list">{metrics.map(m=><details className="definition-item" key={m.id}>
          <summary><span><strong>{metricTitle(m.id)}</strong><small>{m.version}</small></span><Icon name="chevron" /></summary>
          <div><h3>Definition</h3><p>{m.definition}</p><h3>Limitations</h3><p>{m.limitations}</p>
            <small>Source document · {m.document}</small></div>
        </details>)}</div>}</>}
      <div className="reference-links"><a href="#data-quality">Inspect data quality and provenance</a></div>
    </Panel>
  </>
}
