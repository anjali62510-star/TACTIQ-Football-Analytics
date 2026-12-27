import type { IconName } from './components/Icon'

export const navigation: { id: string; label: string; icon: IconName; group: string; description: string }[] = [
  { id: 'overview', label: 'Overview', icon: 'grid', group: 'Workspace', description: 'A central view of football intelligence will appear here.' },
  { id: 'matches', label: 'Match Explorer', icon: 'match', group: 'Workspace', description: 'Match discovery will be available in a later milestone.' },
  { id: 'lab', label: 'Tactical Lab', icon: 'lab', group: 'Workspace', description: 'Tactical exploration is planned for a later milestone.' },
  { id: 'teams', label: 'Team Profiles', icon: 'team', group: 'Analysis', description: 'Team profiles are planned for a later milestone.' },
  { id: 'players', label: 'Player Profiles', icon: 'player', group: 'Analysis', description: 'Player profiles are planned for a later milestone.' },
  { id: 'compare', label: 'Comparison Studio', icon: 'compare', group: 'Analysis', description: 'Comparison tools are planned for a later milestone.' },
  { id: 'brief', label: 'Intelligence Brief', icon: 'brief', group: 'Analysis', description: 'Evidence-linked briefs are planned for a later milestone.' },
  { id: 'methodology', label: 'Methodology', icon: 'book', group: 'Reference', description: 'The methodology library is planned for a later milestone.' },
  { id: 'foundation', label: 'Design System', icon: 'layers', group: 'Reference', description: 'Frontend component foundation.' },
]
