import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const frontendRoot = fileURLToPath(new URL('..', import.meta.url))
const repoRoot = resolve(frontendRoot, '..')
const python = process.env.TACTIQ_PYTHON || resolve(repoRoot, '.venv', 'Scripts', 'python.exe')
const database = process.env.TACTIQ_BENCH_DATABASE
if (!database) throw new Error('Set TACTIQ_BENCH_DATABASE to the verified existing intermediate SQLite file')
const databaseUrl = `sqlite:///file:${database.replaceAll('\\', '/')}?mode=ro&uri=true`
const apiPort = Number(process.env.TACTIQ_BENCH_API_PORT || 18110)
const vitePort = Number(process.env.TACTIQ_BENCH_VITE_PORT || 14174)
const baseUrl = `http://127.0.0.1:${vitePort}`
const repeats = Number(process.env.TACTIQ_BENCH_REPEATS || 5)
const browserPath = process.env.TACTIQ_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
if (!Number.isInteger(repeats) || repeats < 3 || repeats > 20) throw new Error('TACTIQ_BENCH_REPEATS must be 3–20')

function summarize(values) {
  const sorted = [...values].sort((a, b) => a - b)
  const pick = p => sorted[Math.max(0, Math.ceil(sorted.length * p) - 1)]
  return { samples_ms: values.map(x => Number(x.toFixed(2))), p50_ms: Number(pick(.50).toFixed(2)),
    p95_ms: Number(pick(.95).toFixed(2)) }
}

const children = []
function start(command, args, cwd, env) {
  const child = spawn(command, args, { cwd, env: { ...process.env, ...env }, stdio: 'pipe', windowsHide: true })
  child.stdout.resume()
  child.stderr.resume()
  children.push(child)
  return child
}
async function ready(url, child) {
  for (let i = 0; i < 100; i++) {
    if (child.exitCode !== null) throw new Error(`Benchmark service exited early: ${url}`)
    try { if ((await fetch(url)).ok) return } catch { /* Wait for local startup. */ }
    await new Promise(resolve => setTimeout(resolve, 150))
  }
  throw new Error(`Benchmark service did not start: ${url}`)
}
const serverCode = `
import os, sqlite3, uvicorn
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool
from backend.tactiq_api.app import create_app
uri = Path(os.environ['TACTIQ_READONLY_DB']).resolve().as_uri() + '?mode=ro'
def connect():
    connection = sqlite3.connect(uri, uri=True, timeout=30, check_same_thread=False)
    connection.execute('PRAGMA query_only=ON')
    return connection
engine = create_engine('sqlite://', creator=connect, poolclass=NullPool)
application = create_app(sessionmaker(bind=engine, expire_on_commit=False))
uvicorn.run(application, host='127.0.0.1', port=int(os.environ['TACTIQ_BENCH_API_PORT']))
`
const api = start(python, ['-B', '-c', serverCode], repoRoot,
  { TACTIQ_READONLY_DB: resolve(database), TACTIQ_BENCH_API_PORT: String(apiPort), PYTHONDONTWRITEBYTECODE: '1' })
await ready(`http://127.0.0.1:${apiPort}/api/v1/health`, api)
const vite = start(process.execPath, [resolve(frontendRoot, 'node_modules/vite/bin/vite.js'),
  '--host', '127.0.0.1', '--port', String(vitePort), '--strictPort'], frontendRoot,
  { TACTIQ_DEV_API_TARGET: `http://127.0.0.1:${apiPort}`, VITE_API_BASE_URL: '/api/v1' })
await ready(baseUrl, vite)
const browser = await chromium.launch({ executablePath: browserPath, headless: true })
const navigation = []
const filtering = []
const responseBytes = []
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  const pageErrors = []
  const failedRequests = []
  page.on('pageerror', error => pageErrors.push(error.message))
  page.on('requestfailed', request => failedRequests.push({ url: request.url(), error: request.failure()?.errorText }))
  for (let index = 0; index < repeats; index++) {
    const started = performance.now()
    await page.goto(`${baseUrl}/#overview`, { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Football intelligence' }).waitFor({ state: 'visible', timeout: 60000 })
    await page.getByRole('heading', { name: 'Imported archive' }).waitFor({ state: 'visible', timeout: 60000 })
    const dashboardResponse = await fetch(`http://127.0.0.1:${apiPort}/api/v1/workspace/dashboard`)
    if (!dashboardResponse.ok)
      throw new Error(`Dashboard API returned ${dashboardResponse.status}: ${await dashboardResponse.text()}`)
    responseBytes.push({ scope: 'unfiltered dashboard', bytes: (await dashboardResponse.arrayBuffer()).byteLength })
    navigation.push(performance.now() - started)

    const competition = page.getByLabel('Dashboard competition')
    const options = await competition.locator('option').evaluateAll(items => items.map(item => ({
      value: item.value, text: item.textContent?.trim() || '',
    })))
    assert(options.some(option => option.value === '37'), 'Real WSL competition 37 is absent from dashboard options')
    const filterStart = performance.now()
    const beforeCompetitionFetch = await page.locator('.data-freshness time').getAttribute('datetime')
    await competition.selectOption('37')
    await page.waitForFunction(previous => {
      const current = document.querySelector('.data-freshness time')?.getAttribute('datetime')
      return Boolean(current && current !== previous)
    },
      beforeCompetitionFetch, { timeout: 60000 })
    const competitionResponse = await fetch(`http://127.0.0.1:${apiPort}/api/v1/workspace/dashboard?competition_id=37`)
    if (!competitionResponse.ok)
      throw new Error(`Competition filter API returned ${competitionResponse.status}: ${await competitionResponse.text()}`)
    const competitionBytes = (await competitionResponse.arrayBuffer()).byteLength
    const season = page.getByLabel('Dashboard season')
    const seasonOptions = await season.locator('option').evaluateAll(items => items.map(item => item.value))
    assert(seasonOptions.includes('281'), `Real WSL season 281 is absent from dashboard options; hash=${await page.evaluate(() => location.hash)}, competition=${await competition.inputValue()}, options=${seasonOptions.join(',')}`)
    const beforeSeasonFetch = await page.locator('.data-freshness time').getAttribute('datetime')
    await season.selectOption('281')
    await page.waitForFunction(previous => {
      const current = document.querySelector('.data-freshness time')?.getAttribute('datetime')
      return Boolean(current && current !== previous)
    },
      beforeSeasonFetch, { timeout: 60000 })
    const filteredResponse = await fetch(`http://127.0.0.1:${apiPort}/api/v1/workspace/dashboard?competition_id=37&season_id=281`)
    if (!filteredResponse.ok)
      throw new Error(`Season filter API returned ${filteredResponse.status}: ${await filteredResponse.text()}`)
    await page.getByRole('heading', { name: 'Recent imported matches' }).waitFor({ state: 'visible' })
    responseBytes.push({ scope: 'WSL 2023/24 dashboard', bytes: (await filteredResponse.arrayBuffer()).byteLength,
      competition_only_bytes: competitionBytes })
    filtering.push(performance.now() - filterStart)
  }
  if (pageErrors.length) throw new Error(`Browser page errors: ${pageErrors.join('; ')}`)
  console.log(JSON.stringify({
    environment: { browser: 'Chromium via Playwright', viewport: '1440x1000', base_url: baseUrl,
      repeats, data: 'real API responses; requires an already-running API bound to the verified 36-match DB' },
    cache_conditions: 'first navigation and subsequent repeats; browser/OS HTTP and filesystem caches are not forcibly cleared',
    dashboard_render: summarize(navigation),
    dashboard_filter_to_WSL_2023_24: summarize(filtering),
    api_response_bytes: responseBytes,
    page_errors: pageErrors,
  }, null, 2))
} finally {
  await browser.close()
  for (const child of children) child.kill()
}
