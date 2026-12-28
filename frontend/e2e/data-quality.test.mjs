import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { chromium } from 'playwright-core'
const frontend=fileURLToPath(new URL('..',import.meta.url)), root=resolve(frontend,'..')
const python=process.env.TACTIQ_PYTHON || resolve(root,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python')
const browserPath=process.env.TACTIQ_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const url='http://127.0.0.1:14132'
function start(command,args,cwd,env={}) {
  const p=spawn(command,args,{cwd,env:{...process.env,...env},stdio:'pipe',windowsHide:true})
  p.stdout.resume();p.stderr.resume();return p
}
async function ready(address,p) {
  for(let i=0;i<150;i++) {
    if(p.exitCode!==null) throw new Error('Local service exited.')
    try { if((await fetch(address)).ok) return } catch { /* Starting. */ }
    await new Promise(r=>setTimeout(r,200))
  }
  throw new Error('Local service unavailable.')
}
test('quality workspace validates, traces and exports on desktop and mobile',{timeout:360000},async()=>{
  const dir=await mkdtemp(resolve(tmpdir(),'tactiq-quality-'))
  const api=start(python,['-m','uvicorn','backend.tactiq_api.app:app','--host','127.0.0.1','--port','18032'],root,
    {TACTIQ_QUALITY_DATABASE:resolve(dir,'runs.sqlite3')})
  const vite=start(process.execPath,[resolve(frontend,'node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port','14132','--strictPort'],frontend,
    {TACTIQ_DEV_API_TARGET:'http://127.0.0.1:18032',VITE_API_BASE_URL:'/api/v1'})
  let browser
  try {
    await ready('http://127.0.0.1:18032/api/v1/health',api);await ready(url,vite)
    browser=await chromium.launch({executablePath:browserPath,headless:true})
    const page=await browser.newPage({viewport:{width:1440,height:1000}})
    let release
    const gate=new Promise(r=>{release=r})
    await page.route('**/api/v1/data-quality/overview*',async route=>{await gate;await route.abort()})
    await page.goto(url+'/#data-quality')
    await page.getByRole('status',{name:'Loading preview'}).waitFor()
    release()
    await page.getByRole('button',{name:'Retry'}).waitFor()
    await page.unroute('**/api/v1/data-quality/overview*')
    await page.getByRole('button',{name:'Retry'}).click()
    await page.getByText('No validation run').first().waitFor()
    await page.getByRole('button',{name:'Run validation'}).click()
    await page.getByRole('heading',{name:'Validation summary'}).waitFor({timeout:120000})
    await page.getByRole('link',{name:'Export CSV'}).waitFor({timeout:120000})
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth)
    if(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR)
      await page.screenshot({path:resolve(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR,'tactiq-quality-desktop.png')})
    await page.getByRole('tab',{name:'Issues'}).click()
    await page.getByRole('table',{name:'Validation issues'}).waitFor()
    await page.getByLabel('Severity').selectOption('critical')
    await page.getByText('No matching issues').waitFor()
    await page.getByRole('tab',{name:'Reliability'}).click()
    await page.getByRole('heading',{name:'Competition intelligence',exact:true}).waitFor()
    await page.getByRole('tab',{name:'Provenance'}).click()
    await page.getByLabel('Source identifier').fill('8658')
    await page.getByRole('button',{name:'Find source'}).click()
    await page.getByText('Source record 1').waitFor()
    await page.getByRole('tab',{name:'Run history'}).click()
    await page.getByRole('table',{name:'Validation runs'}).waitFor()
    await page.setViewportSize({width:390,height:900})
    await page.getByRole('tab',{name:'Overview'}).click()
    await page.getByRole('heading',{name:'Field coverage'}).waitFor()
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth)
    if(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR)
      await page.screenshot({path:resolve(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR,'tactiq-quality-mobile.png')})
    assert.equal(await page.getByRole('heading',{name:'Data Quality & Reliability'}).count(),1)
  } finally {
    await browser?.close();api.kill();vite.kill()
    await rm(dir,{recursive:true,force:true,maxRetries:10,retryDelay:200})
  }
})
