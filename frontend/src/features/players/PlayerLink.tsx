export function PlayerLink({ id, name }: { id: number | null | undefined; name: string | null | undefined }) {
  const label = name || (id != null ? 'Player ' + id : 'Player unavailable')
  return id == null ? <>{label}</> : <a className="player-link" href={'#player/' + id}>{label}</a>
}
