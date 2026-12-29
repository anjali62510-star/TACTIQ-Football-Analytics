import { useResource } from '../api/useResource'
import { RequestState } from '../components/RequestState'
import { PageHeader, Panel, SectionHeader, StateMessage } from '../components/ui'
interface MethodologyData { version:string; metrics:{id:string;version:string;definition:string;limitations:string;document:string}[] }
export function Methodology() {
  const result=useResource<MethodologyData>('/methodology')
  return <>
    <PageHeader eyebrow="Reference workspace" title="Methodology" description="Definitions and limitations for source-backed metrics." />
    <Panel><SectionHeader title="Metric definitions" />
      {result.status==='loading'?<RequestState status="loading" retry={result.retry} />:
       result.status==='error'?<RequestState status="error" message={result.message} retry={result.retry} />:
       !result.data.metrics.length?<StateMessage kind="empty" title="No definitions">No metric definitions are available.</StateMessage>:
       <div className="workspace-cards">{result.data.metrics.map(m=><article className="workspace-tile" key={m.id}>
         <strong>{m.id.replaceAll('_',' ')}</strong><span>{m.version}</span><p>{m.definition}</p><p>{m.limitations}</p>
         <small>{m.document}</small></article>)}</div>}
      <p><a href="#data-quality">Inspect data quality and provenance</a></p>
    </Panel>
  </>
}
