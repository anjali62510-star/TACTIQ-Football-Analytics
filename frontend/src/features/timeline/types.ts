export type EventCategory = 'goal' | 'own_goal' | 'shot' | 'substitution' | 'yellow_card' | 'red_card' | 'foul' | 'other'
export interface TimelineEvent {
  event_id: string; event_index: number; period: number; timestamp: string | null; elapsed_ms: number | null
  event_type: string; category: EventCategory; team_id: number | null; team_name: string | null
  player_id: number | null; player_name: string | null; recipient_id: number | null; recipient_name: string | null
  attributes: Record<string, unknown>
}
export const categoryLabels: Record<EventCategory, string> = {
  goal: 'Goal', own_goal: 'Own goal', shot: 'Shot', substitution: 'Substitution',
  yellow_card: 'Yellow card', red_card: 'Red card', foul: 'Foul', other: 'Other',
}
export const periodLabels: Record<number, string> = {
  1: 'First half', 2: 'Second half', 3: 'Extra time · first half', 4: 'Extra time · second half', 5: 'Penalty shootout',
}
