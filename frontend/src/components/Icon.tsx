import type { SVGProps } from 'react'

const paths = {
  target: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M18 12a6 6 0 1 1-12 0 6 6 0 0 1 12 0 M14 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0',
  activity: 'M2 12h5l3-8 4 16 3-8h5',
  network: 'M5 5l7 7 7-7 M5 19l7-7 7 7 M7 5a2 2 0 1 1-4 0 2 2 0 0 1 4 0 M21 5a2 2 0 1 1-4 0 2 2 0 0 1 4 0 M7 19a2 2 0 1 1-4 0 2 2 0 0 1 4 0 M21 19a2 2 0 1 1-4 0 2 2 0 0 1 4 0 M14 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0',
  clock: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M12 6v6l4 3',
  compass: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M16 8l-2.5 5.5L8 16l2.5-5.5z',
  database: 'M20 5c0 2-3.6 3-8 3S4 7 4 5s3.6-3 8-3 8 1 8 3z M4 5v14c0 2 3.6 3 8 3s8-1 8-3V5 M4 12c0 2 3.6 3 8 3s8-1 8-3',
  trophy: 'M8 3h8v6a4 4 0 0 1-8 0z M8 5H4v2a4 4 0 0 0 4 4 M16 5h4v2a4 4 0 0 1-4 4 M12 13v5 M8 21h8 M9 18h6',
  grid: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  match: 'M3 5h18v14H3z M12 5v14 M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  lab: 'M9 3h6 M10 3v7l-6 9a1 1 0 0 0 1 2h14a1 1 0 0 0 1-2l-6-9V3 M8 15h8',
  team: 'M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M14 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M20 21v-2a4 4 0 0 0-3-3.9 M17 3.1a4 4 0 0 1 0 7.8',
  player: 'M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M4 21v-2a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v2',
  compare: 'M4 7h15l-4-4 M20 17H5l4 4 M19 7l-4 4 M5 17l4-4',
  brief: 'M6 3h9l4 4v14H6z M14 3v5h5 M9 12h7 M9 16h7',
  book: 'M3 5c4-2 7-1 9 1 2-2 5-3 9-1v14c-4-2-7-1-9 1-2-2-5-3-9-1z M12 6v14',
  layers: 'M12 3l9 5-9 5-9-5z M3 12l9 5 9-5 M3 16l9 5 9-5',
  menu: 'M3 6h18 M3 12h18 M3 18h18',
  refresh: 'M20 7v5h-5 M4 17v-5h5 M5 9a8 8 0 0 1 14-3l1 6 M4 12l1 6a8 8 0 0 0 14-3',
  close: 'M6 6l12 12 M18 6L6 18',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0 M15 15l6 6',
  chevron: 'M9 6l6 6-6 6',
  check: 'M4 12l5 5L20 6',
  arrow: 'M4 12h16 M14 6l6 6-6 6',
  info: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M12 11v6 M12 7v1',
  alert: 'M12 3l10 18H2z M12 9v5 M12 17v1',
  sliders: 'M4 6h16 M4 12h16 M4 18h16 M8 3v6 M16 9v6 M10 15v6',
} as const

export type IconName = keyof typeof paths

export function Icon({ name, ...props }: SVGProps<SVGSVGElement> & { name: IconName }) {
  return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
    <path d={paths[name]} />
  </svg>
}

export function BrandMark() {
  return <svg className="brand-mark" viewBox="0 0 40 40" fill="none" aria-hidden="true">
    <path d="M4 8h32l-5 7H21l-9 17H4l10-17H4z" fill="currentColor" />
    <path d="M25 20h10l-8 12H17z" fill="currentColor" opacity=".55" />
  </svg>
}
