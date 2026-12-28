// Browser test of the dashboard against a running, freshly seeded stack.
//   npm i -D playwright   (uses your installed Google Chrome)
//   node tests/e2e/dashboard.e2e.mjs http://localhost:5173
// It changes data: use a throw-away database.
import { createRequire } from 'node:module'
import { writeFileSync } from 'node:fs'
const require = createRequire(import.meta.url)
const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright')

const BASE = process.argv[2] || 'http://localhost:5173'
const SHOTS = process.env.SHOTS || '.'
const browser = await chromium.launch({ channel: 'chrome', args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] })
const problems = []
let failed = 0

async function newPage(viewport = { width: 1440, height: 900 }) {
  const context = await browser.newContext({ viewport, acceptDownloads: true })
  const page = await context.newPage()
  page.setDefaultTimeout(20000)
  page.on('pageerror', (e) => problems.push(`pageerror: ${e.message}`))
  page.on('console', (m) => m.type() === 'error' && !m.text().includes('Failed to load resource') && problems.push(`console: ${m.text().slice(0, 200)}`))
  page.on('response', (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`))
  return page
}
async function step(name, fn) {
  try { await fn(); console.log('PASS', name) } catch (e) { failed++; console.log('FAIL', name, '-', e.message.split('\n')[0]) }
}
async function signIn(page, user, password) {
  await page.goto(BASE)
  await page.getByLabel('Username').fill(user)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByText('Operations Overview').waitFor()
}
const nav = (page, name) => page.locator('.MuiDrawer-docked').getByRole('link', { name, exact: true }).click()
const heading = (page, text) => page.getByRole('heading', { name: text }).waitFor()
const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')

const page = await newPage()
await step('wrong password is rejected', async () => {
  await page.goto(BASE)
  await page.getByLabel('Username').fill('admin')
  await page.getByLabel('Password').fill('wrong-password')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByText('Invalid username or password').waitFor()
})
await step('admin signs in; WebSocket connects', async () => {
  await signIn(page, 'admin', 'DroneAdmin#2026')
  await page.getByText('Live updates').waitFor()
})
await step('all navigation pages render', async () => {
  for (const [link, title] of [['Live Cameras', 'Live Camera Monitoring'], ['AI Detection', 'AI Detection Monitoring'], ['Drones', 'Drone Management'],
    ['Drone Map', 'Interactive Drone Map'], ['Alerts', 'Alert Management'], ['Incidents', 'Incident Management'], ['Analytics & Reports', 'Analytics & Reports'],
    ['Camera Management', 'Camera Management'], ['Users', 'User Management'], ['Settings & Security', 'Settings & Security'], ['Audit Logs', 'Audit Logs'], ['Overview', 'Operations Overview']]) {
    await nav(page, link)
    await heading(page, title)
    await page.waitForTimeout(500)
    await page.screenshot({ path: `${SHOTS}/${link.split(' ')[0]}.png` })
  }
})
await step('video camera streams real frames and AI records person detections', async () => {
  await nav(page, 'Live Cameras')
  const card = page.locator('.MuiPaper-root', { hasText: 'Sample Perimeter Video' }).last()
  await card.getByRole('button', { name: 'Start' }).click()
  await page.waitForFunction(() => [...document.querySelectorAll('img')].some((i) => i.alt === 'Sample Perimeter Video' && i.naturalWidth > 0), null, { timeout: 30000 })
  await page.waitForTimeout(9000)
  await page.screenshot({ path: `${SHOTS}/live-running.png` })
  await nav(page, 'AI Detection')
  await page.getByRole('cell', { name: 'person', exact: true }).first().waitFor()
  await page.screenshot({ path: `${SHOTS}/detections-running.png` })
})
await step('unreachable RTSP camera shows offline, not a fake feed', async () => {
  await nav(page, 'Live Cameras')
  const card = page.locator('.MuiPaper-root', { hasText: 'not configured' }).last()
  await card.getByRole('button', { name: 'Start' }).click()
  await card.getByText(/No video: offline/).waitFor({ timeout: 45000 })
  await card.getByRole('button', { name: 'Stop' }).click()
})
await step('browser webcam frames are analysed', async () => {
  await nav(page, 'AI Detection')
  await page.getByRole('button', { name: 'Start webcam' }).click()
  await page.getByText(/detection\(s\) in .* ms/).waitFor()
  await page.getByRole('button', { name: 'Stop webcam' }).click()
})
await step('simulated drone connects, takes off and telemetry updates live', async () => {
  await nav(page, 'Drones')
  await page.getByRole('button', { name: 'Connect' }).click()
  await page.getByRole('button', { name: 'Take off' }).click()
  await page.getByText(/(taking_off|hovering) · alt ([5-9]|1\d|20)\./).first().waitFor()
  await page.getByRole('button', { name: 'North' }).click()
  await page.getByText(/moving|hovering/).first().waitFor()
  await page.screenshot({ path: `${SHOTS}/drone-flying.png` })
  await page.getByRole('button', { name: 'Land', exact: true }).click()
})
await step('simulated scenario raises a live alert', async () => {
  await nav(page, 'AI Detection')
  await page.getByRole('button', { name: 'Create SIMULATED alert' }).click()
  await page.getByText(/SIMULATED CRITICAL alert/).waitFor()
})
await step('alert is acknowledged and turned into an incident', async () => {
  await nav(page, 'Alerts')
  await page.getByRole('cell', { name: /SIMULATED weapon scenario/ }).first().click()
  await page.getByRole('dialog').getByRole('button', { name: 'Acknowledge' }).click()
  await page.getByRole('dialog').waitFor({ state: 'detached' })
  await page.getByRole('cell', { name: /SIMULATED weapon scenario/ }).first().click()
  await page.getByRole('dialog').getByRole('button', { name: 'Create incident' }).click()
  await page.getByRole('heading', { name: /Incident #/ }).waitFor()
})
await step('incident: status, note, evidence and PDF report', async () => {
  await page.getByLabel('Investigator note').fill('Reviewed on camera')
  await page.getByRole('button', { name: 'Add', exact: true }).click()
  await page.getByText('Reviewed on camera').waitFor()
  await page.getByRole('combobox', { name: 'Status' }).click()
  await page.getByRole('option', { name: 'INVESTIGATING' }).click()
  await page.getByText('Status changed from OPEN to INVESTIGATING').waitFor()
  await page.locator('input[type=file]').setInputFiles({ name: 'proof.png', mimeType: 'image/png', buffer: png })
  await page.getByRole('cell', { name: 'proof.png' }).waitFor()
  const [file] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'PDF report' }).click()])
  if (!file.suggestedFilename().endsWith('.pdf')) throw new Error('no pdf')
  await page.screenshot({ path: `${SHOTS}/incident.png`, fullPage: true })
})
await step('CSV export and analytics PDF download', async () => {
  await nav(page, 'Incidents')
  await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Export CSV' }).click()])
  await nav(page, 'Analytics & Reports')
  await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Download PDF' }).click()])
})
await step('camera add and delete', async () => {
  await nav(page, 'Camera Management')
  await page.getByRole('button', { name: 'Add camera' }).click()
  await page.getByRole('dialog').getByLabel('Name').fill('E2E camera')
  await page.getByRole('dialog').getByRole('button', { name: 'Save' }).click()
  const row = page.getByRole('row', { name: /E2E camera/ })
  await row.waitFor()
  page.once('dialog', (d) => d.accept())
  await row.getByRole('button', { name: 'Delete' }).click()
  await row.waitFor({ state: 'detached' })
})
await step('user add, settings save', async () => {
  await nav(page, 'Users')
  await page.getByRole('button', { name: 'Add user' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Username').fill('e2euser')
  await dialog.getByLabel('Email').fill('e2e@example.com')
  await dialog.getByLabel('Temporary password').fill('E2ePassword#1')
  await dialog.getByRole('button', { name: 'Save' }).click()
  await page.getByRole('cell', { name: 'e2euser' }).waitFor()
  await nav(page, 'Settings & Security')
  await page.getByLabel('crowd min people').fill('4')
  await page.getByRole('button', { name: 'Save settings' }).click()
  await page.getByText('Settings saved').waitFor()
})
await step('viewer is read-only', async () => {
  const viewer = await newPage()
  await signIn(viewer, 'viewer', 'DroneViewer#2026')
  for (const hidden of ['Users', 'Audit Logs', 'Camera Management', 'AI Detection']) {
    if (await viewer.locator('.MuiDrawer-docked').getByRole('link', { name: hidden }).count()) throw new Error(`${hidden} visible`)
  }
  await nav(viewer, 'Incidents')
  await heading(viewer, 'Incident Management')
  if (await viewer.getByRole('button', { name: 'New incident' }).count()) throw new Error('viewer can create')
})
await step('narrow (phone) layout has no sideways scroll', async () => {
  const phone = await newPage({ width: 390, height: 844 })
  await signIn(phone, 'operator', 'DroneOperator#2026')
  for (const path of ['/', '/alerts', '/drones']) {
    if (path !== '/') { await phone.getByRole('button', { name: 'menu' }).click(); await phone.locator('.MuiDrawer-modal').getByRole('link', { name: path === '/alerts' ? 'Alerts' : 'Drones', exact: true }).click() }
    await phone.waitForTimeout(1200)
    const extra = await phone.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    await phone.screenshot({ path: `${SHOTS}/phone${path.replace('/', '-')}.png` })
    if (extra > 2) throw new Error(`${path} overflows by ${extra}px`)
  }
})
await step('sign out', async () => {
  await page.getByRole('button', { name: 'sign out' }).click()
  await page.getByRole('button', { name: 'Sign in' }).waitFor()
})

await browser.close()
console.log(problems.length ? `Browser problems:\n${[...new Set(problems)].join('\n')}` : 'No browser console errors or 5xx responses')
console.log(failed ? `${failed} step(s) FAILED` : 'All steps passed')
process.exit(failed ? 1 : 0)
