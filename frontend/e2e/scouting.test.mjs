import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { chromium } from 'playwright-core'

const frontend = fileURLToPath(new URL('..', import.meta.url))
const root = resolve(frontend,'..')
const python = process.env.TACTIQ_PYTHON || resolve(root,'.venv',process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
const browserPath = process.env.TACTIQ_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const url = 'http://127.0.0.1:14128'
function start(command,args,cwd,env={}) {
  const p = spawn(command,args,{cwd,env:{...process.env,...env},stdio:'pipe',windowsHide:true})
  p.stdout.resume(); p.stderr.resume()
  return p
}
async function ready(address,p) {
  for (let i=0;i<150;i++) {
    if (p.exitCode !== null) throw new Error('Local service exited.')
    try { if ((await fetch(address)).ok) return } catch { /* Starting. */ }
    await new Promise(r => setTimeout(r,200))
  }
  throw new Error('Local service unavailable.')
}
async function width(page) {
  await page.waitForFunction(() => document.documentElement.scrollWidth <= innerWidth,null,{timeout:10000})
}

test('scouting uses real matches, scoped evidence and responsive controls', { timeout:300000 }, async () => {
  const api = start(python,['-m','uvicorn','backend.tactiq_api.app:app','--host','127.0.0.1','--port','18028'],root)
  const vite = start(process.execPath,[resolve(frontend,'node_modules/vite/bin/vite.js'),'--host','127.0.0.1',
    '--port','14128','--strictPort'],frontend,{ TACTIQ_DEV_API_TARGET:'http://127.0.0.1:18028',VITE_API_BASE_URL:'/api/v1' })
  let browser
  try {
    await ready('http://127.0.0.1:18028/api/v1/health',api); await ready(url,vite)
    browser = await chromium.launch({executablePath:browserPath,headless:true})
    const page = await browser.newPage({viewport:{width:1440,height:1000}})
    await page.goto(url+'/#scouting')
    const team = page.getByLabel('Scouting team')
    await team.locator('option[value="779"]').waitFor({state:'attached',timeout:60000})
    await team.focus(); await page.keyboard.press('ArrowDown')
    await team.selectOption('779')
    await page.getByRole('checkbox').first().waitFor({timeout:60000})
    assert.equal(await page.getByRole('checkbox').count(),2)
    await page.getByRole('button',{name:'Analyze matches'}).click()
    await page.getByRole('heading',{name:'Aggregate performance'}).waitFor({timeout:90000})
    await page.getByRole('heading',{name:'Tactical fingerprint'}).waitFor()
    await page.getByRole('heading',{name:'Recurring findings'}).waitFor()
    await page.getByText('2 selected matches').waitFor()
    await width(page)
    assert.match(page.url(), /scouting\?/)
    if (process.env.TACTIQ_SCOUT_SCREENSHOT_DIR)
      await page.screenshot({path:resolve(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR,'tactiq-scouting-desktop.png')})
    await page.setViewportSize({width:390,height:900})
    await page.getByRole('heading',{name:'Tactical fingerprint'}).evaluate(el => el.scrollIntoView({block:'start'}))
    await width(page)
    if (process.env.TACTIQ_SCOUT_SCREENSHOT_DIR)
      await page.screenshot({path:resolve(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR,'tactiq-scouting-mobile.png')})
    await page.setViewportSize({width:1440,height:1000})
    await page.getByText('No recurring findings',{exact:true}).waitFor()
    const evidence = page.getByRole('table',{name:'Selected match evidence'}).getByRole('link').first()
    const href = await evidence.getAttribute('href')
    assert.match(href,/^#match\/(3869685|3869519)$/)
    await evidence.click()
    await page.getByRole('heading',{name:'Match Center'}).waitFor({timeout:90000})
    await page.goBack()
    await page.getByRole('heading',{name:'Aggregate performance'}).waitFor({timeout:90000})
    await page.getByLabel('Competition').selectOption('43')
    await page.getByLabel('Season').selectOption('106')
    await page.getByRole('checkbox').first().waitFor({timeout:60000})
    await page.getByRole('button',{name:'Clear selection'}).click()
    assert.equal(await page.getByRole('button',{name:'Analyze matches'}).isDisabled(),true)
    await page.getByRole('checkbox').first().check()
    await page.getByRole('button',{name:'Analyze matches'}).click()
    await page.getByText('No recurring findings',{exact:true}).waitFor({timeout:90000})
    await team.selectOption('771')
    await page.getByRole('checkbox').first().waitFor({timeout:60000})
    await page.route('**/teams/771/scouting?*', route => route.fulfill({status:503,json:{error:{message:'Unavailable'}}}))
    await page.getByRole('button',{name:'Analyze matches'}).click()
    await page.getByRole('button',{name:'Retry'}).waitFor({timeout:60000})
    await page.unroute('**/teams/771/scouting?*')
    await page.getByRole('button',{name:'Retry'}).click()
    await page.getByRole('heading',{name:'Aggregate performance'}).waitFor({timeout:90000})
    await page.getByText(/Multiple competition or season scopes/).waitFor()
    await team.selectOption('785')
    await page.getByRole('checkbox').first().waitFor({timeout:60000})
    await page.getByRole('button',{name:'Analyze matches'}).click()
    await page.getByRole('heading',{name:'Aggregate performance'}).waitFor({timeout:90000})
    await width(page)
  } finally {
    await browser?.close(); api.kill(); vite.kill()
  }
})
