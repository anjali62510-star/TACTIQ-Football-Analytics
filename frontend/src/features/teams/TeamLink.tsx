export function TeamLink({ id, name }: { id: number; name: string | null | undefined }) {
  return <a className="team-link" href={'#team/' + id}>{name || 'Team ' + id}</a>
}
