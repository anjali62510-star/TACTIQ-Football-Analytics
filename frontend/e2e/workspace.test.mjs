import { test, after } from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { chromium } from 'playwright-core'

const frontend = fileURLToPath(new URL('..', import.meta.url))
const root = resolve(frontend, '..')
const python = process.env.TACTIQ_PYTHON || resolve(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
const browserPath = process.env.TACTIQ_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const children = []
let browser
function start(command, args, cwd, env = {}) {
  const child = spawn(command, args, { cwd, env: { ...process.env, ...env }, stdio: 'pipe', windowsHide: true })
  child.stdout.resume(); child.stderr.resume()
  children.push(child)
  return child
}
async function ready(url, child) {
  for (let i = 0; i < 100; i++) {
    if (child.exitCode !== null) throw new Error('Local test service exited early.')
    try { if ((await fetch(url)).ok) return } catch { /* Wait for startup. */ }
    await new Promise(resolve => setTimeout(resolve, 150))
  }
  throw new Error('Local test service did not start: ' + url)
}
after(async () => {
  await browser?.close()
  for (const child of children) child.kill()
})

test('real SQLite match workspace in desktop and mobile browsers', { timeout: 90000 }, async () => {
  const api = start(python, ['-m', 'uvicorn', 'backend.tactiq_api.app:app', '--host', '127.0.0.1', '--port', '18000'], root)
  await ready('http://127.0.0.1:18000/api/v1/health', api)
  const vite = start(process.execPath, [resolve(frontend, 'node_modules/vite/bin/vite.js'), '--host', '127.0.0.1',
    '--port', '14173', '--strictPort'], frontend, { TACTIQ_DEV_API_TARGET: 'http://127.0.0.1:18000', VITE_API_BASE_URL: '/api/v1' })
  await ready('http://127.0.0.1:14173', vite)
  browser = await chromium.launch({ executablePath: browserPath, headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  await page.goto('http://127.0.0.1:14173')
  await page.locator('a[href="#match/3869685"]').waitFor()
  for (const id of [3869685, 3869519, 8658]) assert.equal(await page.locator('a[href="#match/' + id + '"]').count(), 1)
  if (process.env.TACTIQ_SCREENSHOT_DIR) await page.screenshot({ path: resolve(process.env.TACTIQ_SCREENSHOT_DIR, 'tactiq-match-explorer.png'), fullPage: true })
  // Discovery uses the loaded archive without repeating match-list requests.
  let listRequests = 0
  page.on('request', request => { if (new URL(request.url()).pathname === '/api/v1/matches') listRequests++ })
  const search = page.getByLabel('Search matches')
  await search.fill('  aRgEnTiNa  ')
  assert.equal(await page.locator('.match-row').count(), 2)
  await search.fill('France')
  assert.equal(await page.locator('.match-row').count(), 2)
  await search.fill('3869519')
  assert.equal(await page.locator('.match-row').count(), 1)
  await search.fill('no such match')
  await page.getByText('No matching matches').waitFor()
  await page.getByRole('button', { name: 'Clear search' }).click()
  assert.equal(listRequests, 0)
  for (const sort of ['oldest', 'home', 'away', 'competition', 'goals-high', 'goals-low', 'newest']) {
    await page.getByLabel('Sort by').selectOption(sort)
    assert.equal(await page.locator('.match-row').count(), 3)
  }
  await page.getByLabel('Competition').selectOption('43')
  await page.getByLabel('Season').selectOption('106')
  await page.getByLabel('Team', { exact: true }).selectOption('779')
  await page.getByLabel('Match result').selectOption('home')
  assert.equal(await page.locator('.match-row').count(), 1)
  assert.equal(await page.locator('.match-row').getAttribute('href'), '#match/3869519')
  await page.getByRole('button', { name: 'Clear all filters' }).click()
  await page.getByLabel('Competition').selectOption('43')
  await page.getByLabel('Season').selectOption('106')
  await page.locator('a[href="#match/3869685"]').click()
  await page.getByRole('heading', { name: 'Match Center' }).waitFor()
  await page.getByRole('table', { name: 'Team statistics' }).waitFor()
  if (process.env.TACTIQ_SCREENSHOT_DIR) await page.screenshot({ path: resolve(process.env.TACTIQ_SCREENSHOT_DIR, 'tactiq-match-center.png'), fullPage: true })
  const metrics = await (await fetch('http://127.0.0.1:18000/api/v1/matches/3869685/metrics')).json()
  const xg = page.getByRole('row').filter({ hasText: 'Expected goals (xG)' }).getByRole('cell')
  const passes = page.getByRole('row').filter({ hasText: 'Pass completion' }).getByRole('cell')
  assert.deepEqual(await xg.allTextContents(), metrics.team.teams.map(t => t.xg.toFixed(2)))
  assert.deepEqual(await passes.allTextContents(), metrics.team.teams.map(t => t.pass_completion_pct.toFixed(1) + '%'))
  assert.ok(await page.getByRole('heading', { name: 'Argentina' }).count())
  assert.ok(await page.getByRole('heading', { name: 'France' }).count())
  await page.goBack()
  await page.getByLabel('Competition').waitFor()
  assert.equal(await page.getByLabel('Competition').inputValue(), '43')
  await page.goForward()
  await page.getByRole('heading', { name: 'Match Center' }).waitFor()
  await page.reload()
  await page.getByRole('heading', { name: 'Match Center' }).waitFor()
  await page.locator('main').getByRole('link', { name: 'Match Explorer' }).click()
  await page.locator('a[href="#match/3869519"]').click()
  await page.getByRole('table', { name: 'Team statistics' }).waitFor()
  assert.ok(await page.getByRole('heading', { name: 'Croatia' }).count())
  await page.setViewportSize({ width: 390, height: 844 })
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  if (process.env.TACTIQ_SCREENSHOT_DIR) await page.screenshot({ path: resolve(process.env.TACTIQ_SCREENSHOT_DIR, 'tactiq-mobile-center.png'), fullPage: true })
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('link', { name: 'Match Explorer' }).first().click()
  await page.locator('a[href="#match/8658"]').waitFor()
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  await page.route('**/api/v1/matches/8658/metrics', route => route.abort())
  await page.locator('a[href="#match/8658"]').click()
  await page.getByRole('button', { name: 'Retry' }).waitFor()
  await page.unroute('**/api/v1/matches/8658/metrics')
  await page.getByRole('button', { name: 'Retry' }).click()
  await page.getByRole('table', { name: 'Team statistics' }).waitFor()
  // Simulate an incomplete metric response only in the browser test.
  const incomplete = await (await fetch('http://127.0.0.1:18000/api/v1/matches/8658/metrics')).json()
  incomplete.team.teams[0].xg = null
  incomplete.team.teams[0].pass_completion_pct = null
  await page.route('**/api/v1/matches/8658/metrics', route => route.fulfill({ json: incomplete }))
  await page.reload()
  await page.getByRole('table', { name: 'Team statistics' }).waitFor()
  const missing = page.getByRole('row').filter({ hasText: 'Expected goals (xG)' }).getByRole('cell').first()
  assert.equal(await missing.textContent(), 'Unavailable')
  const discoveryPage = await browser.newPage({ viewport: { width: 800, height: 900 } })
  let release
  const gate = new Promise(resolve => { release = resolve })
  await discoveryPage.route('**/api/v1/matches?*', async route => { await gate; await route.continue() })
  await discoveryPage.goto('http://127.0.0.1:14173', { waitUntil: 'domcontentloaded' })
  await discoveryPage.getByRole('status', { name: 'Loading preview' }).waitFor()
  release()
  await discoveryPage.locator('.match-row').first().waitFor()
  assert.ok(await discoveryPage.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  await discoveryPage.unroute('**/api/v1/matches?*')
  await discoveryPage.goto('http://127.0.0.1:14173/#match/999999999')
  await discoveryPage.getByRole('button', { name: 'Retry' }).waitFor()
  await discoveryPage.getByRole('link', { name: 'Match Explorer' }).last().click()
  await discoveryPage.goto('http://127.0.0.1:14173/#match/nope')
  await discoveryPage.getByText('Invalid match link').waitFor()
  await discoveryPage.route('**/api/v1/matches?*', route => route.abort())
  await discoveryPage.goto('http://127.0.0.1:14173')
  await discoveryPage.getByRole('button', { name: 'Retry' }).waitFor()
  await discoveryPage.unroute('**/api/v1/matches?*')
  await discoveryPage.getByRole('button', { name: 'Retry' }).click()
  await discoveryPage.locator('.match-row').first().waitFor()
  await discoveryPage.close()
  await page.close()
})
