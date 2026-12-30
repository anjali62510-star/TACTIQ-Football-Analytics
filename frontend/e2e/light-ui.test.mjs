import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { chromium } from 'playwright-core'

const frontend = fileURLToPath(new URL('..', import.meta.url))
const root = resolve(frontend, '..')
const python = process.env.TACTIQ_PYTHON || resolve(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
const browserPath = process.env.TACTIQ_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const base = 'http://127.0.0.1:14145'
function start(command, args, cwd, env = {}) {
  const p = spawn(command, args, { cwd, env: { ...process.env, ...env }, stdio: 'pipe', windowsHide: true })
  p.stdout.resume(); p.stderr.resume()
  return p
}
async function ready(url, process) {
  for (let i = 0; i < 150; i++) {
    if (process.exitCode !== null) throw new Error('Local service exited')
    try { if ((await fetch(url)).ok) return } catch { /* Starting */ }
    await new Promise(resolve => setTimeout(resolve, 200))
  }
  throw new Error('Local service unavailable')
}

test('light workspace keeps scoped data, navigation and responsive layouts usable', { timeout: 240000 }, async () => {
  const api = start(python, ['-m', 'uvicorn', 'backend.tactiq_api.app:app', '--host', '127.0.0.1', '--port', '18045'], root)
  const vite = start(process.execPath, [resolve(frontend, 'node_modules/vite/bin/vite.js'), '--host', '127.0.0.1', '--port', '14145', '--strictPort'], frontend, { TACTIQ_DEV_API_TARGET: 'http://127.0.0.1:18045' })
  let browser
  try {
    await ready(base + '/api/v1/health', api); await ready(base, vite)
    browser = await chromium.launch({ executablePath: browserPath, headless: true })
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
    page.setDefaultTimeout(15000)
    const errors = []
    page.on('pageerror', error => errors.push(String(error)))
    await page.goto(base + '/#overview')
    await page.getByRole('heading', { name: 'Imported archive' }).waitFor({ timeout: 60000 })
    await page.getByLabel('Dashboard competition').selectOption('43')
    await page.getByLabel('Dashboard season').selectOption('106')
    await page.getByRole('heading', { name: 'Goals by match' }).waitFor()
    assert.match(page.url(), /competition=43.*season=106/)
    let dashboardRequests = 0
    const countDashboard = request => { if (request.url().includes('/workspace/dashboard')) dashboardRequests++ }
    page.on('request', countDashboard)
    const fetched = await page.locator('.data-freshness time').getAttribute('datetime')
    await page.getByRole('button', { name: 'Refresh displayed data' }).click()
    await page.getByRole('heading', { name: 'Imported archive' }).waitFor()
    await page.waitForFunction(previous => document.querySelector('.data-freshness time')?.getAttribute('datetime') !== previous &&
      !!document.querySelector('.data-freshness time'), fetched)
    assert.equal(dashboardRequests, 1)
    assert.equal(await page.getByLabel('Dashboard competition').inputValue(), '43')
    assert.equal(await page.getByLabel('Dashboard season').inputValue(), '106')
    page.off('request', countDashboard)
    await page.goto(base + '/#match/3869685')
    const matchNav = page.getByRole('navigation', { name: 'Match workflows' })
    await matchNav.getByRole('link', { name: 'Shot map', exact: true }).click()
    await page.getByRole('heading', { name: 'Interactive shot map' }).waitFor({ timeout: 60000 })
    await page.waitForFunction(() => document.querySelector('.match-jump-links a[aria-current="location"]')?.textContent === 'Shot map' && Math.abs(document.getElementById('match-shots').getBoundingClientRect().top - 88) < 30, null, { timeout: 20000 })
    assert.ok(await page.locator('#match-shots').evaluate(el => Math.abs(el.getBoundingClientRect().top - 88) < 30))
    await page.goto(base + '/#overview')
    await page.getByRole('heading', { name: 'Imported archive' }).waitFor({ timeout: 60000 })
    await page.getByRole('button', { name: 'Collapse sidebar' }).click()
    await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Match Explorer', exact: true }).click()
    await page.getByRole('heading', { name: 'Match Explorer' }).waitFor()
    await page.getByRole('button', { name: 'Expand sidebar' }).click()
    await page.getByRole('combobox', { name: 'Search TACTIQ' }).fill('Argentina')
    await page.getByRole('listbox', { name: 'Search results' }).getByRole('option').first().waitFor({ timeout: 60000 })
    await page.keyboard.press('Escape')
    for (const width of [820, 390]) {
      await page.setViewportSize({ width, height: 900 })
      for (const route of ['overview', 'matches', 'match/3869685', 'player/5503', 'team/779', 'compare', 'competition-intelligence', 'data-quality', 'methodology', 'foundation']) {
        await page.goto('about:blank')
        await page.goto(base + '/#' + route, { waitUntil: 'domcontentloaded', timeout: 15000 })
        await page.locator('main h1:visible').first().waitFor({ timeout: 60000 })
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, route + ' overflow at ' + width)
      }
    }
    await page.goto(base + '/#match/3869685')
    await page.getByLabel('Jump to section').selectOption('match-lineups', { timeout: 60000 })
    assert.equal(await page.locator('#match-lineups').evaluate(el => el.open), true)
    assert.equal(await page.getByText('Historical dataset').isVisible(), true)
    await page.getByRole('button', { name: 'Open navigation' }).click()
    await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Overview', exact: true }).click()
    await page.getByRole('heading', { name: 'Imported archive' }).waitFor({ timeout: 60000 })
    assert.deepEqual(errors, [])
  } finally { if (browser) await browser.close(); api.kill(); vite.kill() }
})
