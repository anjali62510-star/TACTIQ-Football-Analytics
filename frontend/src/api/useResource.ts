import { useLayoutEffect, useState } from 'react'
import { getJson, resourceCache } from './client'

export type Resource<T> = { status: 'loading' } | { status: 'error'; message: string } | { status: 'success'; data: T }

// Short-lived, per-tab cache for read-only API results. Keys include every query parameter.
const cache = resourceCache
const cacheDuration = 30_000

export function useResource<T>(path: string | null) {
  const [result, setResult] = useState<{ path: string | null; resource: Resource<T>; fetchedAt?: number }>({ path: null, resource: { status: 'loading' } })
  const [attempt, setAttempt] = useState(0)
  useLayoutEffect(() => {
    if (!path) return
    const controller = new AbortController()
    const saved = cache.get(path)
    if (saved && saved.expires > Date.now()) {
      setResult({ path, resource: { status: 'success', data: saved.data as T }, fetchedAt: saved.expires - cacheDuration })
      return
    }
    setResult({ path, resource: { status: 'loading' } })
    getJson<T>(path, controller.signal).then(data => {
      if (!controller.signal.aborted) {
        if (cache.size >= 100) cache.delete(cache.keys().next().value!)
        const fetchedAt = Date.now()
        cache.set(path, { data, expires: fetchedAt + cacheDuration })
        setResult({ path, resource: { status: 'success', data }, fetchedAt })
      }
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) setResult({ path, resource: { status: 'error',
        message: error instanceof Error ? error.message : 'The request failed.' } })
    })
    return () => controller.abort()
  }, [path, attempt])
  const resource: Resource<T> = result.path === path && path !== null ? result.resource : { status: 'loading' }
  return { ...resource, fetchedAt: result.path === path ? result.fetchedAt : undefined, retry: () => {
    if (path) cache.delete(path)
    setResult({ path: null, resource: { status: 'loading' } }); setAttempt(a => a + 1)
  } }
}
