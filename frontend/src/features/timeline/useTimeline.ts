import { useLayoutEffect, useState } from 'react'
import { getJson, queryPath } from '../../api/client'
import type { Page } from '../../api/client'
import { loadTimelinePages, orderEvents } from './timeline'
import type { TimelineEvent } from './types'

export function useTimeline(id: number) {
  const [state, setState] = useState<{ id: number; events?: TimelineEvent[]; error?: string }>({ id: 0 })
  const [attempt, setAttempt] = useState(0)
  useLayoutEffect(() => {
    const controller = new AbortController()
    setState({ id })
    loadTimelinePages(offset => getJson<Page<TimelineEvent>>(
      queryPath('/matches/' + id + '/timeline', { limit: 200, offset }), controller.signal))
      .then(events => { if (!controller.signal.aborted) setState({ id, events: orderEvents(events) }) })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setState({ id, error: error instanceof Error ? error.message : 'Timeline unavailable.' })
      })
    return () => controller.abort()
  }, [id, attempt])
  return { ...(state.id === id ? state : { id }), retry: () => setAttempt(n => n + 1) }
}
