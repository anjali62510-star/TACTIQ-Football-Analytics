import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { chromium } from 'playwright-core'
const frontend = fileURLToPath(new URL('..',import.meta.url))
const root = resolve(frontend,'..')
const python = process.env.TACTIQ_PYTHON || resolve(root,'.venv',process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
const browserPath = process.env.TACTIQ_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const url = 'http://127.0.0.1:14129'
function start(command,args,cwd,env={}) {
  const p=spawn(command,args,{cwd,env:{...process.env,...env},stdio:'pipe',windowsHide:true})
  p.stdout.resume(); p.stderr.resume(); return p
}
async function ready(address,p) {
  for (let i=0;i<150;i++) {
    if (p.exitCode !== null) throw new Error('Local service exited.')
    try { if ((await fetch(address)).ok) return } catch { /* Starting. */ }
    await new Promise(r=>setTimeout(r,200))
  }
  throw new Error('Local service unavailable.')
}
test('player scouting uses real data and navigates evidence on desktop and mobile',{timeout:300000},async()=>{
  const api=start(python,['-m','uvicorn','backend.tactiq_api.app:app','--host','127.0.0.1','--port','18029'],root)
  const vite=start(process.execPath,[resolve(frontend,'node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port','14129','--strictPort'],frontend,
    {TACTIQ_DEV_API_TARGET:'http://127.0.0.1:18029',VITE_API_BASE_URL:'/api/v1'})
  let browser
  try {
    await ready('http://127.0.0.1:18029/api/v1/health',api); await ready(url,vite)
    browser=await chromium.launch({executablePath:browserPath,headless:true})
    const page=await browser.newPage({viewport:{width:1440,height:1000}})
    await page.goto(url+'/#player-scouting')
    await page.getByLabel('Search player').fill('Messi')
    await page.getByLabel('Team', {exact:true}).selectOption('779')
    await page.getByLabel('Sort by').selectOption('goals')
    await page.getByLabel('Sort order').selectOption('desc')
    await page.getByRole('button',{name:'Apply filters'}).click()
    const card=page.locator('.ps-card').filter({hasText:'Messi'}).first()
    await card.waitFor({timeout:120000})
    assert.match(page.url(),/q=Messi/)
    await card.click()
    await page.getByRole('heading',{name:'Appearance coverage'}).waitFor({timeout:120000})
    await page.getByRole('heading',{name:'Match-by-match trend'}).waitFor()
    await page.getByRole('heading',{name:'Consistency findings'}).waitFor()
    assert.ok(await page.getByRole('checkbox').count() >= 2)
    assert.ok(await page.getByRole('link',{name:'Open player profile'}).count())
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth)
    if(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR)
      await page.screenshot({path:resolve(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR,'tactiq-player-scouting-desktop.png')})
    await page.setViewportSize({width:390,height:900})
    await page.getByRole('heading',{name:'Match-by-match trend'}).evaluate(el=>el.scrollIntoView({block:'start'}))
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth)
    if(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR)
      await page.screenshot({path:resolve(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR,'tactiq-player-scouting-mobile.png')})
    await page.setViewportSize({width:1440,height:1000})
    await page.getByRole('checkbox').first().uncheck()
    await page.getByRole('button',{name:'Apply match selection'}).click()
    await page.getByRole('link',{name:'Reset match scope'}).waitFor({timeout:120000})
    await page.getByRole('link',{name:'Open player profile'}).click()
    await page.getByRole('heading',{name:/Performance|Player profile/i}).first().waitFor({timeout:120000})
    let release
    const gate = new Promise(resolve => { release = resolve })
    await page.route('**/api/v1/player-scouting?*', async route => { await gate; await route.abort() })
    await page.goto(url+'/#player-scouting?q=zzzz-no-such-player')
    await page.getByRole('status',{name:'Loading preview'}).waitFor({timeout:60000})
    release()
    await page.getByRole('button',{name:'Retry'}).waitFor({timeout:60000})
    await page.unroute('**/api/v1/player-scouting?*')
    await page.getByRole('button',{name:'Retry'}).click()
    await page.getByText('No players found').waitFor({timeout:120000})
  } finally { await browser?.close(); api.kill(); vite.kill() }
})
