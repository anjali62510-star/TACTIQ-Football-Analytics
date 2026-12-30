import { useEffect, useRef, useState } from 'react'
import { getJson, paths } from '../../api/client'
import type { Match, Page } from '../../api/client'
import type { Resource } from '../../api/useResource'

// Read every page once so discovery and ordering apply to the whole archive.
export async function fetchArchive(signal: AbortSignal): Promise<Match[]> {
  const records = new Map<number, Match>()
  let offset = 0
  while (true) {
    const page = await getJson<Page<Match>>(paths.matches({ limit: 200, offset }), signal)
    for (const match of page.items) records.set(match.match_id, match)
    offset += page.items.length
    if (offset >= page.total) return [...records.values()]
    if (!page.items.length) throw new Error('The match archive changed while loading. Please retry.')
  }
}

export function useMatchArchive(active: boolean) {
  const cache = useRef<Match[] | null>(null)
  const [resource, setResource] = useState<Resource<Match[]>>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  const [fetchedAt, setFetchedAt] = useState<number | undefined>()
  useEffect(() => {
    if (!active || cache.current !== null) return
    const controller = new AbortController()
    setResource({ status: 'loading' })
    fetchArchive(controller.signal).then(data => {
      if (!controller.signal.aborted) {
        setFetchedAt(Date.now())
        cache.current = data
        setResource({ status: 'success', data })
      }
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) setResource({ status: 'error', message: error instanceof Error ? error.message : 'Archive unavailable.' })
    })
    return () => controller.abort()
  }, [active, attempt])
  const reload = () => {
    cache.current = null
    setFetchedAt(undefined)
    setResource({ status: 'loading' })
    setAttempt(a => a + 1)
  }
  return { ...resource, fetchedAt, refresh: reload, retry: reload }
}
