import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { readFile } from 'node:fs/promises'
import { chromium } from 'playwright-core'
import { pdfContent } from '../tests/pdf-inspection.mjs'

const frontend = fileURLToPath(new URL('..', import.meta.url))
const root = resolve(frontend, '..')
const python = process.env.TACTIQ_PYTHON || resolve(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
const browserPath = process.env.TACTIQ_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const url = 'http://127.0.0.1:14127'
function start(command, args, cwd, env = {}) {
  const child = spawn(command, args, { cwd, env:{ ...process.env, ...env }, stdio:'pipe', windowsHide:true })
  child.stdout.resume(); child.stderr.resume()
  return child
}
async function ready(address, child) {
  for (let i=0; i<150; i++) {
    if (child.exitCode !== null) throw new Error('Local service exited early.')
    try { if ((await fetch(address)).ok) return } catch { /* Starting. */ }
    await new Promise(r => setTimeout(r, 200))
  }
  throw new Error('Local service did not start.')
}
async function verifyWidth(page) {
  await page.waitForFunction(() => document.documentElement.scrollWidth <= innerWidth, null, { timeout:10000 })
}

test('real intelligence briefs, responsive controls and PDF download', { timeout:300000 }, async () => {
  const api = start(python, ['-m','uvicorn','backend.tactiq_api.app:app','--host','127.0.0.1','--port','18027'], root)
  const vite = start(process.execPath, [resolve(frontend,'node_modules/vite/bin/vite.js'),'--host','127.0.0.1',
    '--port','14127','--strictPort'], frontend, { TACTIQ_DEV_API_TARGET:'http://127.0.0.1:18027', VITE_API_BASE_URL:'/api/v1' })
  let browser
  try {
    await ready('http://127.0.0.1:18027/api/v1/health', api)
    await ready(url, vite)
    browser = await chromium.launch({ executablePath:browserPath, headless:true })
    const page = await browser.newPage({ viewport:{ width:1440, height:1000 }, acceptDownloads:true })
    await page.goto(url + '/#brief')
    const select = page.getByLabel('Report match')
    await select.locator('option[value="3869685"]').waitFor({ state:'attached', timeout:60000 })
    assert.equal(await page.locator('.brief-document').count(), 0)
    await select.selectOption('3869685')
    await page.getByRole('button', { name:'Generate report' }).focus()
    await page.keyboard.press('Enter')
    const document = page.getByRole('article', { name:'Intelligence report' })
    await document.getByRole('heading', { name:'Argentina vs France' }).waitFor({ timeout:90000 })
    await document.getByRole('heading', { name:'Match statistics' }).waitFor()
    await verifyWidth(page)
    if (process.env.TACTIQ_BRIEF_SCREENSHOT_DIR)
      await page.screenshot({ path:resolve(process.env.TACTIQ_BRIEF_SCREENSHOT_DIR,'tactiq-intelligence-brief-desktop.png') })
    await page.setViewportSize({ width:390, height:900 })
    await document.scrollIntoViewIfNeeded()
    await verifyWidth(page)
    if (process.env.TACTIQ_BRIEF_SCREENSHOT_DIR)
      await page.screenshot({ path:resolve(process.env.TACTIQ_BRIEF_SCREENSHOT_DIR,'tactiq-intelligence-brief-mobile.png') })
    await page.setViewportSize({ width:1440, height:1000 })
    await page.getByLabel('Methodology and limitations').uncheck()
    assert.equal(await document.getByRole('heading', { name:'Methodology and limitations' }).count(), 0)
    let aiCalls = 0
    await page.route('**/insights/*/explanation', async route => {
      aiCalls++
      if (aiCalls === 1) {
        await route.fulfill({ status:503, json:{ error:{ message:'AI explanations are not configured.' } } })
      } else {
        const id = new URL(route.request().url()).pathname.split('/').at(-2)
        await route.fulfill({ status:200, json:{ status:'generated', explanation:{ insight_id:id,
          summary:'Browser test summary', evidence_explanation:'Browser test evidence',
          tactical_interpretation:'Browser test hypothesis', limitations:['Event data only'],
          confidence_label:'Limited', provider:'test', model:'test-model', generated_at:'2026-01-01' } } })
      }
    })
    await document.getByRole('button', { name:'Explain with AI' }).first().click()
    await document.getByRole('alert').getByText(/not configured/).waitFor()
    assert.equal(aiCalls, 1)
    await document.getByRole('button', { name:'Retry explanation' }).first().click()
    await document.getByText('Possible tactical interpretation: Browser test hypothesis').waitFor()
    assert.equal(aiCalls, 2)
    await page.evaluate(() => { window.print = () => { window.__briefPrinted = true } })
    await page.getByRole('button', { name:'Print report' }).click()
    assert.equal(await page.evaluate(() => window.__briefPrinted), true)
    await document.getByRole('heading', { name:'Match statistics' }).waitFor()
    const downloadEvent = page.waitForEvent('download')
    await page.getByRole('button', { name:'Download PDF' }).click()
    const download = await downloadEvent
    assert.equal(download.suggestedFilename(), 'TACTIQ-brief-3869685.pdf')
    const { raw, text } = pdfContent(await readFile(await download.path()))
    assert.ok(raw.startsWith('%PDF-'))
    for (const marker of ['Argentina vs France','Match statistics','Tactical findings','Browser test hypothesis','Page 1 of'])
      assert.ok(text.includes(marker), marker)
    assert.ok(!text.includes('Methodology and limitations'))
    for (const [id, title] of [['3869519','Argentina vs Croatia'],['8658','France vs Croatia']]) {
      await select.selectOption(id)
      assert.equal(await document.count(), 0)
      await page.getByRole('button', { name:'Generate report' }).click()
      await document.getByRole('heading', { name:title }).waitFor({ timeout:90000 })
      await verifyWidth(page)
    }
    await page.getByLabel('Methodology and limitations').check()
    await document.getByRole('heading', { name:'Methodology and limitations' }).waitFor()
    await page.getByRole('button', { name:'Refresh report' }).click()
    await document.getByRole('heading', { name:'France vs Croatia' }).waitFor({ timeout:90000 })
    await page.route('**/matches/3869685/intelligence-brief', route =>
      route.fulfill({ status:503, json:{ error:{ message:'Report unavailable.' } } }))
    await select.selectOption('3869685')
    await page.getByRole('button', { name:'Generate report' }).click()
    await page.getByRole('button', { name:'Retry' }).waitFor({ state:'attached', timeout:60000 })
    assert.equal(await document.count(), 0)
    await page.unroute('**/matches/3869685/intelligence-brief')
    await page.getByRole('button', { name:'Retry' }).click()
    await document.getByRole('heading', { name:'Argentina vs France' }).waitFor({ timeout:90000 })
    await page.close()
  } finally {
    await browser?.close()
    api.kill(); vite.kill()
  }
})
