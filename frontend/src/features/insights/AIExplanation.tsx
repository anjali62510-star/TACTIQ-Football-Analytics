import { useEffect, useRef, useState } from 'react'
import { ApiError, postJson } from '../../api/client'
import { Button } from '../../components/ui'

export interface Explanation {
  insight_id: string; summary: string; evidence_explanation: string
  tactical_interpretation: string; limitations: string[]
  confidence_label: 'High' | 'Moderate' | 'Limited'
  provider: string; model: string; generated_at: string
}
interface ExplanationResponse {
  status: 'generated' | 'insufficient_evidence'
  explanation: Explanation | null; message: string | null; evidence_fingerprint: string
}

export function ExplanationContent({ explanation: e }: { explanation: Explanation }) {
  return <div className="ai-explanation">
    <div className="evidence-label">Generated interpretation</div>
    <h4>AI explanation</h4>
    <p>{e.summary}</p>
    <h5>Numerical evidence</h5><p>{e.evidence_explanation}</p>
    <h5>Possible tactical interpretation</h5><p>{e.tactical_interpretation}</p>
    <h5>Limitations</h5><ul>{e.limitations.map(l => <li key={l}>{l}</li>)}</ul>
    <p className="ai-provenance">Evidence confidence · {e.confidence_label}</p>
    <p className="ai-provenance">{e.provider} · {e.model} · <time dateTime={e.generated_at}>{e.generated_at}</time></p>
  </div>
}

export function AIExplanation({ matchId, insightId }: { matchId: number; insightId: string }) {
  const [state, setState] = useState<'idle' | 'loading' | 'success' | 'error' | 'unavailable' | 'insufficient'>('idle')
  const [response, setResponse] = useState<ExplanationResponse | null>(null)
  const [message, setMessage] = useState('')
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])
  async function requestExplanation() {
    controller.current?.abort()
    const current = new AbortController()
    controller.current = current
    setState('loading')
    try {
      const data = await postJson<ExplanationResponse>('/matches/' + matchId + '/insights/' + insightId + '/explanation', current.signal)
      if (current.signal.aborted) return
      setResponse(data)
      setState(data.status === 'generated' && data.explanation ? 'success' : 'insufficient')
    } catch (error) {
      if (current.signal.aborted) return
      setMessage(error instanceof Error ? error.message : 'Explanation request failed.')
      setState(error instanceof ApiError && error.status === 503 ? 'unavailable' : 'error')
    }
  }
  return <div className="ai-action">
    {state === 'idle' && <Button onClick={requestExplanation}>Explain with AI</Button>}
    {state === 'loading' && <p role="status">Preparing explanation…</p>}
    {(state === 'error' || state === 'unavailable') && <div role="alert">
      <p>{state === 'unavailable' ? 'AI explanations unavailable. ' : ''}{message}</p>
      <Button onClick={requestExplanation}>Retry explanation</Button>
    </div>}
    {state === 'insufficient' && <p role="status">{response?.message || 'Insufficient evidence.'}</p>}
    {state === 'success' && response?.explanation && <div aria-live="polite"><ExplanationContent explanation={response.explanation} /></div>}
  </div>
}
