import type { IconName } from './components/Icon'

export const navigation: { id: string; label: string; icon: IconName; group: string; description: string }[] = [
  { id: 'overview', label: 'Overview', icon: 'grid', group: 'Workspace', description: 'Explore the imported football intelligence archive.' },
  { id: 'matches', label: 'Match Explorer', icon: 'match', group: 'Match & competition', description: 'Discover imported matches and open the match workspace.' },
  { id: 'teams', label: 'Team Profiles', icon: 'team', group: 'Team intelligence', description: 'Explore source-backed team performance.' },
  { id: 'players', label: 'Player Profiles', icon: 'player', group: 'Player intelligence', description: 'Explore source-backed player performance.' },
  { id: 'player-scouting', label: 'Player Scouting', icon: 'target', group: 'Player intelligence', description: 'Explore cross-match player evidence.' },
  { id: 'compare', label: 'Comparison Studio', icon: 'compare', group: 'Analysis tools', description: 'Compare source-backed team and player performance.' },
  { id: 'competition-intelligence', label: 'Competition Intelligence', icon: 'trophy', group: 'Match & competition', description: 'Explore competition samples and trends.' },
  { id: 'opposition', label: 'Opposition Analysis', icon: 'brief', group: 'Scouting & preparation', description: 'Prepare evidence-backed opposition reports.' },
  { id: 'scouting', label: 'Scouting Intelligence', icon: 'compass', group: 'Scouting & preparation', description: 'Explore recurring team patterns across matches.' },
  { id: 'brief', label: 'Intelligence Brief', icon: 'brief', group: 'Reports & reference', description: 'Generate source-backed match reports.' },
  { id: 'methodology', label: 'Methodology', icon: 'book', group: 'Reports & reference', description: 'Review metric definitions and source limitations.' },
  { id: 'data-quality', label: 'Data Quality', icon: 'database', group: 'Reports & reference', description: 'Inspect data integrity and analytics reliability.' },
  { id: 'foundation', label: 'Design System', icon: 'layers', group: 'Reports & reference', description: 'Frontend component foundation.' },
]

export const navigationGroups = ['Workspace', 'Match & competition', 'Team intelligence', 'Player intelligence', 'Analysis tools', 'Scouting & preparation', 'Reports & reference']
