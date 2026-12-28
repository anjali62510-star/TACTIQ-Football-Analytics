import { test, after } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
const server=await createServer({server:{middlewareMode:true,hmr:false,ws:false},appType:'custom'})
after(()=>server.close())
const { DataQuality }=await server.ssrLoadModule('/src/pages/DataQuality.tsx')
const { navigation }=await server.ssrLoadModule('/src/navigation.ts')
test('quality workspace has accessible controls and loading state',()=>{
  const html=renderToStaticMarkup(createElement(DataQuality))
  for(const text of ['Data Quality &amp; Reliability','Run validation','Match ID','Overview','Issues','Reliability','Provenance','Run history'])
    assert.ok(html.includes(text),text)
  assert.match(html,/role="status"/)
  assert.ok(navigation.some(x=>x.id==='data-quality'))
})
