import type { EventCategory } from './types'

const paths: Record<EventCategory, string> = {
  goal: 'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20z M12 7l4 3-1.5 5h-5L8 10z',
  own_goal: 'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20z M8 12h8 M12 8v8',
  shot: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z',
  substitution: 'M3 8h16l-4-4 M21 16H5l4 4',
  yellow_card: 'M6 3h12v18H6z', red_card: 'M6 3h12v18H6z',
  foul: 'M12 3l10 18H2z M12 9v5 M12 17v1',
  other: 'M5 12h14 M12 5v14',
}
export function TimelineIcon({ category }: { category: EventCategory }) {
  return <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor"
    strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={paths[category]}/></svg>
}
