import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { chromium } from 'playwright-core'
const frontend=fileURLToPath(new URL('..',import.meta.url)), root=resolve(frontend,'..')
const python=process.env.TACTIQ_PYTHON || resolve(root,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python')
const browserPath=process.env.TACTIQ_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const url='http://127.0.0.1:14133'
function start(command,args,cwd,env={}) {
  const p=spawn(command,args,{cwd,env:{...process.env,...env},stdio:'pipe',windowsHide:true})
  p.stdout.resume();p.stderr.resume();return p
}
async function ready(address,p) {
  for(let i=0;i<150;i++) {
    if(p.exitCode!==null) throw new Error('Local service exited.')
    try {if((await fetch(address)).ok) return} catch { /* Starting. */ }
    await new Promise(r=>setTimeout(r,200))
  }
  throw new Error('Local service unavailable.')
}
test('executive workspace connects source-backed workflows and responsive search',{timeout:360000},async()=>{
  const api=start(python,['-m','uvicorn','backend.tactiq_api.app:app','--host','127.0.0.1','--port','18033'],root)
  const vite=start(process.execPath,[resolve(frontend,'node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port','14133','--strictPort'],frontend,
    {TACTIQ_DEV_API_TARGET:'http://127.0.0.1:18033',VITE_API_BASE_URL:'/api/v1'})
  let browser
  try {
    await ready('http://127.0.0.1:18033/api/v1/health',api);await ready(url,vite)
    browser=await chromium.launch({executablePath:browserPath,headless:true})
    const page=await browser.newPage({viewport:{width:1440,height:1000}})
    let release
    const gate=new Promise(r=>{release=r})
    await page.route('**/api/v1/workspace/dashboard*',async route=>{await gate;await route.abort()})
    await page.goto(url)
    await page.getByRole('status',{name:'Loading preview'}).waitFor()
    release()
    await page.getByRole('button',{name:'Retry'}).waitFor()
    await page.unroute('**/api/v1/workspace/dashboard*')
    await page.getByRole('button',{name:'Retry'}).click()
    await page.getByRole('heading',{name:'Football intelligence'}).waitFor()
    await page.getByLabel('Dashboard competition').selectOption('43')
    await page.getByLabel('Dashboard season').selectOption('106')
    await page.getByRole('link',{name:/Competition Intelligence/}).last().click()
    await page.getByRole('link',{name:'Open in Match Explorer'}).click()
    await page.getByRole('heading',{name:'Match Explorer'}).waitFor()
    assert.match(page.url(),/competition=43.*season=106/)
    await page.locator('.match-row').first().click()
    await page.getByRole('heading',{name:'Match Center'}).waitFor()
    await page.getByRole('navigation',{name:'Match workflows'}).getByRole('link',{name:'Create intelligence brief'}).click()
    await page.getByLabel('Report match').waitFor()
    await page.waitForFunction(()=>Array.from(document.querySelectorAll('select')).some(s=>Boolean(s.value)))
    assert.ok(await page.getByLabel('Report match').inputValue())
    await page.goBack()
    await page.getByRole('heading',{name:'Match Center'}).waitFor()
    await page.getByRole('navigation',{name:'Match workflows'}).getByRole('link',{name:'Tactical insights'}).click()
    await page.getByRole('heading',{name:'Tactical insights'}).waitFor()
    await page.locator('.scoreboard-score a').first().click()
    await page.getByRole('heading',{name:'Listed players'}).waitFor({timeout:120000})
    await page.getByRole('navigation',{name:'Team workflows'}).getByRole('link',{name:'Team scouting'}).click()
    await page.getByLabel('Scouting team').waitFor()
    assert.match(page.url(),/team=\d+/)
    await page.goBack()
    await page.getByRole('heading',{name:'Listed players'}).waitFor({timeout:120000})
    await page.getByRole('navigation',{name:'Team workflows'}).getByRole('link',{name:'Opposition analysis'}).click()
    await page.getByRole('heading',{name:'Opposition Analysis'}).waitFor()
    assert.match(page.url(),/season=106/)
    await page.goBack()
    await page.getByRole('heading',{name:'Listed players'}).waitFor({timeout:120000})
    await page.locator('.team-profile .workspace-cards a').first().click()
    await page.getByRole('navigation',{name:'Player workflows'}).getByRole('link',{name:'Player scouting'}).click()
    assert.match(page.url(),/#player-scouting\/\d+\?.*team=/)
    await page.getByRole('heading',{name:'Appearance coverage'}).waitFor({timeout:120000})
    await page.getByRole('navigation',{name:'Analysis references'}).getByRole('link',{name:'Methodology'}).click()
    await page.getByRole('heading',{name:'Metric definitions'}).waitFor()
    await page.goBack()
    await page.getByRole('navigation',{name:'Analysis references'}).getByRole('link',{name:'Data Quality'}).click()
    await page.getByRole('heading',{name:'Data Quality & Reliability'}).waitFor()
    await page.goBack()
    const search=page.getByRole('combobox',{name:'Search TACTIQ'})
    await search.fill('no-such-entity-zz')
    await page.getByText('No matching records.').waitFor()
    await search.fill('Argentina')
    await page.getByRole('option').first().waitFor()
    await search.press('ArrowDown');await search.press('Enter')
    await page.waitForFunction(()=>location.hash.startsWith('#team/'))
    await page.goBack()
    await page.setViewportSize({width:768,height:1000})
    await search.fill('Messi')
    await page.getByRole('option').first().waitFor()
    await search.press('Escape')
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth)
    await page.setViewportSize({width:390,height:900})
    await search.fill('France')
    await page.getByRole('option').first().waitFor()
    await search.press('Escape')
    await page.getByRole('button',{name:'Open navigation'}).click()
    await page.getByRole('navigation',{name:'Main navigation'}).getByRole('link',{name:'Overview'}).click()
    await page.getByRole('heading',{name:'Football intelligence'}).waitFor()
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth)
  } finally {await browser?.close();api.kill();vite.kill()}
})
