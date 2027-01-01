import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { chromium } from 'playwright-core'
const frontend=fileURLToPath(new URL('..',import.meta.url))
const root=resolve(frontend,'..')
const python=process.env.TACTIQ_PYTHON || resolve(root,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python')
const browserPath=process.env.TACTIQ_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const url='http://127.0.0.1:14130'
function start(command,args,cwd,env={}) {
  const p=spawn(command,args,{cwd,env:{...process.env,...env},stdio:'pipe',windowsHide:true})
  p.stdout.resume(); p.stderr.resume(); return p
}
async function ready(address,p) {
  for(let i=0;i<150;i++) {
    if(p.exitCode!==null) throw new Error('Local service exited.')
    try { if((await fetch(address)).ok) return } catch { /* Starting. */ }
    await new Promise(r=>setTimeout(r,200))
  }
  throw new Error('Local service unavailable.')
}
test('opposition analysis generates a source-backed brief on desktop and mobile',{timeout:360000},async()=>{
  const api=start(python,['-m','uvicorn','backend.tactiq_api.app:app','--host','127.0.0.1','--port','18030'],root)
  const vite=start(process.execPath,[resolve(frontend,'node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port','14130','--strictPort'],frontend,
    {TACTIQ_DEV_API_TARGET:'http://127.0.0.1:18030',VITE_API_BASE_URL:'/api/v1'})
  let browser
  try {
    await ready('http://127.0.0.1:18030/api/v1/health',api); await ready(url,vite)
    browser=await chromium.launch({executablePath:browserPath,headless:true})
    const page=await browser.newPage({viewport:{width:1440,height:1000}})
    await page.goto(url+'/#opposition')
    await page.getByLabel('Opponent team').selectOption('779')
    await page.getByRole('checkbox').first().waitFor({timeout:60000})
    assert.equal(await page.getByRole('checkbox').count(),2)
    await page.getByRole('button',{name:'Analyze opposition'}).click()
    await page.getByRole('heading',{name:'Attacking analysis'}).waitFor({timeout:120000})
    await page.getByRole('heading',{name:'Passing analysis'}).waitFor()
    await page.getByRole('heading',{name:'Defensive analysis'}).waitFor()
    await page.getByRole('heading',{name:'Key contributors'}).waitFor()
    assert.match(page.url(),/opposition\?/)
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth)
    await page.getByRole('heading',{name:'Attacking analysis'}).evaluate(el=>el.scrollIntoView({block:'start'}))
    if(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR)
      await page.screenshot({path:resolve(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR,'tactiq-opposition-desktop.png')})
    await page.setViewportSize({width:390,height:900})
    await page.getByRole('heading',{name:'Tactical observations'}).evaluate(el=>el.scrollIntoView({block:'start'}))
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth)
    if(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR)
      await page.screenshot({path:resolve(process.env.TACTIQ_SCOUT_SCREENSHOT_DIR,'tactiq-opposition-mobile.png')})
    await page.setViewportSize({width:1440,height:1000})
    await page.getByText('Source-match observations and optional AI explanations').click()
    const explain=page.getByRole('button',{name:'Explain with AI'}).first()
    await explain.waitFor()
    await page.route('**/insights/*/explanation',route=>route.fulfill({status:503,json:{error:{message:'AI unavailable'}}}))
    await explain.click()
    await page.getByText(/AI explanations unavailable/).waitFor()
    await page.getByRole('button',{name:'Generate preparation brief'}).click()
    await page.getByRole('heading',{name:/Match Preparation Brief/}).waitFor({timeout:120000})
    const download=page.waitForEvent('download')
    await page.getByRole('button',{name:'Download preparation PDF'}).click()
    assert.equal((await download).suggestedFilename(),'TACTIQ-match-preparation.pdf')
    await page.getByRole('heading',{name:'Key contributors'}).waitFor()
    await page.getByText('No qualifying contributors',{exact:true}).waitFor()
    const teamProfile=page.getByRole('link',{name:'Open team profile'}).first()
    assert.match(await teamProfile.getAttribute('href'),/^#team\/779(?:\?|$)/)
    await teamProfile.click()
    await page.getByRole('heading',{name:'Argentina'}).waitFor({timeout:120000})
    await page.goBack()
    await page.getByRole('heading',{name:'Attacking analysis'}).waitFor({timeout:120000})
    await page.getByRole('button',{name:'Clear selection'}).click()
    assert.equal(await page.getByRole('button',{name:'Analyze opposition'}).isDisabled(),true)
  } finally { await browser?.close(); api.kill(); vite.kill() }
})
