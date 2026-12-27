import { useLayoutEffect, useState } from 'react'
import { getJson } from './client'

export type Resource<T> = { status: 'loading' } | { status: 'error'; message: string } | { status: 'success'; data: T }

export function useResource<T>(path: string | null) {
  const [result, setResult] = useState<{ path: string | null; resource: Resource<T> }>({ path: null, resource: { status: 'loading' } })
  const [attempt, setAttempt] = useState(0)
  useLayoutEffect(() => {
    if (!path) return
    const controller = new AbortController()
    setResult({ path, resource: { status: 'loading' } })
    getJson<T>(path, controller.signal).then(data => {
      if (!controller.signal.aborted) setResult({ path, resource: { status: 'success', data } })
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) setResult({ path, resource: { status: 'error',
        message: error instanceof Error ? error.message : 'The request failed.' } })
    })
    return () => controller.abort()
  }, [path, attempt])
  const resource: Resource<T> = result.path === path && path !== null ? result.resource : { status: 'loading' }
  return { ...resource, retry: () => { setResult({ path: null, resource: { status: 'loading' } }); setAttempt(a => a + 1) } }
}
