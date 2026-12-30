import { useLayoutEffect, useState } from 'react'
import { getJson, resourceCache, resourceGeneration } from './client'

export type Resource<T> = { status: 'loading' } | { status: 'error'; message: string } | { status: 'success'; data: T }
const cacheDuration = 30_000
type Entry = { controller: AbortController; promise: Promise<{ data: unknown; fetchedAt: number }>; users: number }
const requests = new Map<string, Entry>()

function acquire(path: string) {
  const generation = resourceGeneration
  const key = generation + ':' + path
  let entry = requests.get(key)
  if (!entry) {
    const controller = new AbortController()
    const promise = getJson<unknown>(path, controller.signal).then(data => {
      const fetchedAt = Date.now()
      if (generation === resourceGeneration && !controller.signal.aborted) {
        if (resourceCache.size >= 100) resourceCache.delete(resourceCache.keys().next().value!)
        resourceCache.set(path, { data, expires: fetchedAt + cacheDuration })
      }
      return { data, fetchedAt }
    }).finally(() => {
      if (requests.get(key)?.controller === controller) requests.delete(key)
    })
    entry = { controller, promise, users: 0 }
    requests.set(key, entry)
  }
  const current = entry
  current.users++
  return { promise: current.promise, release: () => {
    current.users--
    // Strict Mode and adjacent consumers can reuse the request before cancellation.
    queueMicrotask(() => {
      if (!current.users && requests.get(key) === current) {
        requests.delete(key)
        current.controller.abort()
      }
    })
  } }
}

const refreshEvent = 'tactiq:refresh-resources'
export function refreshResources(paths: (string | null)[]) {
  const selected = [...new Set(paths.filter((p): p is string => Boolean(p)))]
  selected.forEach(path => {
    resourceCache.delete(path)
    const key = resourceGeneration + ':' + path
    const pending = requests.get(key)
    if (pending) { requests.delete(key); pending.controller.abort() }
  })
  window.dispatchEvent(new CustomEvent(refreshEvent, { detail: selected }))
}

export function refreshResourceScope(prefix: string, required: (string | null)[] = []) {
  const pendingPaths = [...requests.keys()].map(key => key.slice(key.indexOf(':') + 1))
  refreshResources([...required, ...[...resourceCache.keys(), ...pendingPaths].filter(path => path.startsWith(prefix))])
}

export function useResource<T>(path: string | null) {
  const [result, setResult] = useState<{ path: string | null; resource: Resource<T>; fetchedAt?: number }>(
    { path: null, resource: { status: 'loading' } })
  const [attempt, setAttempt] = useState(0)
  useLayoutEffect(() => {
    function onRefresh(event: Event) {
      if (path && (event as CustomEvent<string[]>).detail.includes(path)) {
        setResult({ path: null, resource: { status: 'loading' } })
        setAttempt(a => a + 1)
      }
    }
    window.addEventListener(refreshEvent, onRefresh)
    return () => window.removeEventListener(refreshEvent, onRefresh)
  }, [path])
  useLayoutEffect(() => {
    if (!path) return
    const saved = resourceCache.get(path)
    if (saved && saved.expires > Date.now()) {
      setResult({ path, resource: { status: 'success', data: saved.data as T }, fetchedAt: saved.expires - cacheDuration })
      return
    }
    let active = true
    setResult({ path, resource: { status: 'loading' } })
    const request = acquire(path)
    request.promise.then(({ data, fetchedAt }) => {
      if (active) setResult({ path, resource: { status: 'success', data: data as T }, fetchedAt })
    }).catch((error: unknown) => {
      if (active) setResult({ path, resource: { status: 'error',
        message: error instanceof Error ? error.message : 'The request failed.' } })
    })
    return () => { active = false; request.release() }
  }, [path, attempt])
  const resource: Resource<T> = result.path === path && path !== null ? result.resource : { status: 'loading' }
  const refresh = () => {
    if (!path || resource.status === 'loading') return
    refreshResources([path])
  }
  return { ...resource, resourcePath: path, fetchedAt: result.path === path ? result.fetchedAt : undefined, refresh, retry: refresh }
}
