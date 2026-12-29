import { useEffect, useId, useRef, useState } from 'react'
import { queryPath } from '../../api/client'
import { useResource } from '../../api/useResource'
import type { EntityType, SearchResults } from './types'
import { Icon } from '../../components/Icon'
import './search.css'

export function GlobalSearch() {
  const [input,setInput]=useState(''),[query,setQuery]=useState(''),[open,setOpen]=useState(false)
  const [kind,setKind]=useState<EntityType|'all'>('all'),[active,setActive]=useState(-1)
  const id=useId(), inputRef=useRef<HTMLInputElement>(null)
  useEffect(()=>{
    const timer=window.setTimeout(()=>setQuery(input.trim()),250)
    return ()=>window.clearTimeout(timer)
  },[input])
  useEffect(()=>{
    const shortcut=(e:KeyboardEvent)=>{
      if((e.ctrlKey || e.metaKey) && e.key.toLowerCase()==='k'){
        e.preventDefault(); inputRef.current?.focus(); setOpen(true)
      }
    }
    window.addEventListener('keydown',shortcut)
    return ()=>window.removeEventListener('keydown',shortcut)
  },[])
  const current=input.trim()===query && query.length>=2
  const result=useResource<SearchResults>(open && current?queryPath('/workspace/search',{
    q:query,kind,limit:kind==='all'?5:20}):null)
  const groups=current && result.status==='success'?result.data.groups:[]
  const items=groups.flatMap(g=>g.items)
  function close() { setOpen(false);setActive(-1) }
  function select(href:string) { window.location.hash=href;setInput('');setQuery('');setKind('all');close() }
  function changeKind(k:EntityType|'all') { setKind(k);setActive(-1);inputRef.current?.focus() }
  return <div className="global-search" onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget as Node|null)) close()}}>
    <label className="sr-only" htmlFor={id}>Search TACTIQ</label>
    <div className="global-search-input"><Icon name="search" />
      <input ref={inputRef} id={id} role="combobox" aria-autocomplete="list" aria-expanded={open && current}
        aria-controls={id+'-results'} aria-activedescendant={active>=0?id+'-option-'+active:undefined}
        placeholder="Search teams, players, matches" value={input} maxLength={100}
        onFocus={()=>setOpen(true)} onChange={e=>{setInput(e.target.value);setKind('all');setActive(-1);setOpen(true)}}
        onKeyDown={e=>{
          if(e.key==='Escape') {e.preventDefault();close();return}
          if(e.key==='ArrowDown' || e.key==='ArrowUp') {
            e.preventDefault();setOpen(true)
            if(items.length) setActive(i=>e.key==='ArrowDown'?(i+1)%items.length:(i<=0?items.length-1:i-1))
          }
          if(e.key==='Enter' && open && active>=0 && items[active]) {e.preventDefault();select(items[active].href)}
        }} /><kbd aria-hidden="true">Ctrl K</kbd>
    </div>
    {open && input.trim().length>=2 && <div className="global-search-popup">
      {!current || result.status==='loading'?<p role="status">Searching…</p>:
        result.status==='error'?<p role="alert">{result.message} <button type="button" onClick={result.retry}>Retry</button></p>:
        !items.length?<p role="status">No matching records.</p>:null}
      <div role="listbox" id={id+'-results'} aria-label="Search results">
        {groups.map(g=><div key={g.type} role="group" aria-label={g.type}>
          <div className="search-group-title">{g.type}</div>
          {g.items.map(item=>{const index=items.indexOf(item);return <a key={item.id} id={id+'-option-'+index}
            role="option" aria-selected={active===index} href={item.href} tabIndex={-1}
            onMouseDown={e=>e.preventDefault()} onClick={e=>{e.preventDefault();select(item.href)}}>
            <strong>{item.title}</strong><small>{item.detail || 'Source ID '+item.id}</small></a>})}
        </div>)}
      </div>
      <div className="search-more">{groups.filter(g=>g.has_more && kind==='all').map(g=><button key={g.type}
        type="button" onClick={()=>changeKind(g.type)}>More {g.type} results</button>)}
        {kind!=='all' && <button type="button" onClick={()=>changeKind('all')}>All result types</button>}</div>
    </div>}
  </div>
}
