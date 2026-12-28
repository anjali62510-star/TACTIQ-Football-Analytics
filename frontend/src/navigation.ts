import type { IconName } from './components/Icon'

export const navigation: { id: string; label: string; icon: IconName; group: string; description: string }[] = [
  { id: 'overview', label: 'Overview', icon: 'grid', group: 'Workspace', description: 'A central view of football intelligence will appear here.' },
  { id: 'matches', label: 'Match Explorer', icon: 'match', group: 'Workspace', description: 'Match discovery will be available in a later milestone.' },
  { id: 'lab', label: 'Tactical Lab', icon: 'lab', group: 'Workspace', description: 'Tactical exploration is planned for a later milestone.' },
  { id: 'teams', label: 'Team Profiles', icon: 'team', group: 'Analysis', description: 'Explore source-backed team performance.' },
  { id: 'players', label: 'Player Profiles', icon: 'player', group: 'Analysis', description: 'Explore source-backed player performance.' },
  { id: 'player-scouting', label: 'Player Scouting', icon: 'player', group: 'Analysis', description: 'Explore cross-match player evidence.' },
  { id: 'compare', label: 'Comparison Studio', icon: 'compare', group: 'Analysis', description: 'Compare source-backed team and player performance.' },
  { id: 'competition-intelligence', label: 'Competition Intelligence', icon: 'layers', group: 'Analysis', description: 'Explore competition samples and trends.' },
  { id: 'opposition', label: 'Opposition Analysis', icon: 'brief', group: 'Analysis', description: 'Prepare evidence-backed opposition reports.' },
  { id: 'scouting', label: 'Scouting Intelligence', icon: 'lab', group: 'Analysis', description: 'Explore recurring team patterns across matches.' },
  { id: 'brief', label: 'Intelligence Brief', icon: 'brief', group: 'Analysis', description: 'Generate source-backed match reports.' },
  { id: 'methodology', label: 'Methodology', icon: 'book', group: 'Reference', description: 'The methodology library is planned for a later milestone.' },
  { id: 'data-quality', label: 'Data Quality', icon: 'layers', group: 'Reference', description: 'Inspect data integrity and analytics reliability.' },
  { id: 'foundation', label: 'Design System', icon: 'layers', group: 'Reference', description: 'Frontend component foundation.' },
]
