import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { chromium } from 'playwright-core'
const frontend=fileURLToPath(new URL('..',import.meta.url)), root=resolve(frontend,'..')
const python=process.env.TACTIQ_PYTHON || resolve(root,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python')
const browserPath=process.env.TACTIQ_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const url='http://127.0.0.1:14131'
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
test('competition explorer, trends and leaderboards use real data on desktop and mobile',{timeout:360000},async()=>{
  const api=start(python,['-m','uvicorn','backend.tactiq_api.app:app','--host','127.0.0.1','--port','18031'],root)
  const vite=start(process.execPath,[resolve(frontend,'node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port','14131','--strictPort'],frontend,
    {TACTIQ_DEV_API_TARGET:'http://127.0.0.1:18031',VITE_API_BASE_URL:'/api/v1'})
  let browser
  try {
    await ready('http://127.0.0.1:18031/api/v1/health',api);await ready(url,vite)
    browser=await chromium.launch({executablePath:browserPath,headless:true})
    const page=await browser.newPage({viewport:{width:1440,height:1000}})
    let release
    const gate=new Promise(r=>{release=r})
    await page.route('**/api/v1/competition-intelligence?*',async route=>{await gate;await route.abort()})
    await page.goto(url+'/#competition-intelligence')
    await page.getByRole('status',{name:'Loading preview'}).waitFor({timeout:60000})
    release()
    await page.getByRole('button',{name:'Retry'}).waitFor({timeout:60000})
    await page.unroute('**/api/v1/competition-intelligence?*')
    await page.getByRole('button',{name:'Retry'}).click()
    await page.getByLabel('Search competitions').fill('no-such-competition')
    await page.getByRole('button',{name:'Search',exact:true}).click()
    await page.getByText('No competitions found').waitFor({timeout:60000})
    await page.getByLabel('Search competitions').fill('World')
    await page.getByRole('button',{name:'Search',exact:true}).click()
    await page.locator('.competition-card').first().click({timeout:60000})
    await page.getByLabel('Season').selectOption('106')
    await page.getByRole('heading',{name:'Home and away comparison'}).waitFor({timeout:120000})
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth)
    if(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR) {
      await page.getByText('Imported sample',{exact:true}).evaluate(el=>el.scrollIntoView({block:'start'}))
      await page.screenshot({path:resolve(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR,'tactiq-competition-desktop.png')})
    }
    await page.getByRole('button',{name:'Leaderboards',exact:true}).click()
    await page.getByRole('table',{name:'Competition leaderboard'}).waitFor({timeout:120000})
    await page.getByRole('button',{name:/Shots/}).click()
    await page.getByRole('table',{name:'Competition leaderboard'}).getByRole('link').first().click()
    await page.locator('.team-profile').waitFor({timeout:120000})
    await page.goBack()
    await page.getByRole('button',{name:'Players',exact:true}).click()
    await page.getByLabel('Minimum appearances').fill('2')
    const filtered=page.waitForResponse(r=>r.url().includes('/leaderboards?') &&
      r.url().includes('kind=player') && r.url().includes('min_appearances=2') && r.status()===200,{timeout:120000})
    await page.getByRole('button',{name:'Apply filters'}).click()
    await filtered
    try {
      await page.getByRole('table',{name:'Competition leaderboard'}).getByRole('link').first().click({timeout:120000})
    } catch (error) {
      console.error('Leaderboard URL',page.url(),'Page',await page.locator('body').innerText())
      throw error
    }
    await page.locator('.player-profile').waitFor({timeout:120000})
    await page.goBack()
    await page.getByRole('button',{name:'Trends',exact:true}).click()
    await page.getByLabel('Trend measure').selectOption('xg')
    await page.getByRole('heading',{name:'First and second half comparison'}).waitFor({timeout:120000})
    await page.setViewportSize({width:390,height:900})
    await page.getByRole('heading',{name:'Observed trends'}).evaluate(el=>el.scrollIntoView({block:'start'}))
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth)
    if(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR)
      await page.screenshot({path:resolve(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR,'tactiq-competition-mobile.png')})
    await page.getByRole('button',{name:'Matches',exact:true}).click()
    await page.getByRole('table',{name:'Competition matches'}).getByRole('link').first().click()
    await page.getByRole('heading',{name:'Match Center'}).waitFor({timeout:120000})
  } finally { await browser?.close();api.kill();vite.kill() }
})
