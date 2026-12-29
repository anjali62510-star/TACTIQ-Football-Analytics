import { Icon } from './Icon'

/** A typographic identifier derived from the source name. */
export function EntityMark({ name, kind }: { name: string | null; kind: 'team' | 'player' }) {
  const words = (name || '').trim().split(/\s+/).filter(Boolean)
  const letters = kind === 'team' && words.length === 1 ? Array.from(words[0]).slice(0, 3).join('') :
    words.length > 1 ? Array.from(words[0])[0] + Array.from(words[words.length - 1])[0] :
      words.length ? Array.from(words[0])[0] : ''
  return <span className={'entity-mark entity-mark--' + kind} aria-hidden="true">
    {letters ? letters.toLocaleUpperCase() : <Icon name={kind} />}</span>
}
