import { Button, Skeleton, StateMessage } from './ui'

export function RequestState({ status, message, retry }: { status: 'loading' | 'error'; message?: string; retry: () => void }) {
  if (status === 'loading') return <Skeleton />
  return <div className="request-error"><StateMessage kind="error" title="Unable to load data">
    {message || 'The request failed.'}</StateMessage><Button onClick={retry}>Retry</Button></div>
}
