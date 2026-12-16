import { expect, test, type Page } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { resolve } from 'node:path'

const apiBase = `http://127.0.0.1:${process.env.PLAYWRIGHT_API_PORT || '8010'}`
const stage = process.env.UI_UX_CAPTURE_STAGE || 'verification'
const captureScreenshots = process.env.UI_UX_CAPTURE_SCREENSHOTS === 'true'
const evidenceDirectory = resolve(
  process.env.UI_UX_CAPTURE_DIR || '/tmp/digital-kids-ui-ux-evidence',
  stage,
)
const password = 'VisualAudit123!'
const pin = '246810'
const viewports = [
  { name: 'phone-320x568', width: 320, height: 568 },
  { name: 'phone-375x667', width: 375, height: 667 },
  { name: 'phone-390x844', width: 390, height: 844 },
  { name: 'pixel-5-393x851', width: 393, height: 851 },
  { name: 'phone-430x932', width: 430, height: 932 },
  { name: 'zoom-200-effective-720x900', width: 720, height: 900 },
  { name: 'tablet-768x1024', width: 768, height: 1024 },
  { name: 'tablet-820x1180', width: 820, height: 1180 },
  { name: 'tablet-1024x768', width: 1024, height: 768 },
  { name: 'desktop-1280x800', width: 1280, height: 800 },
  { name: 'desktop-1366x768', width: 1366, height: 768 },
  { name: 'desktop-1440x900', width: 1440, height: 900 },
  { name: 'desktop-1600x900', width: 1600, height: 900 },
  { name: 'desktop-1920x1080', width: 1920, height: 1080 },
] as const
const screenshotViewports = new Set(['pixel-5-393x851', 'desktop-1440x900'])

async function capture(page: Page, surface: string) {
  for (const viewport of viewports) {
    await page.setViewportSize(viewport)
    await page.evaluate(() => {
      window.scrollTo(0, 0)
      document.querySelector<HTMLElement>('.app__content')?.scrollTo(0, 0)
    })
    await page.waitForTimeout(60)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
    if (captureScreenshots && screenshotViewports.has(viewport.name)) {
      await page.screenshot({
        path: resolve(evidenceDirectory, `${surface}-${viewport.name}.jpg`),
        type: 'jpeg',
        quality: 76,
        fullPage: true,
      })
    }
  }
}

async function navigateInApp(page: Page, path: string) {
  await page.evaluate((nextPath) => {
    window.history.pushState({}, '', nextPath)
    window.dispatchEvent(new PopStateEvent('popstate'))
  }, path)
}

test('representative public, parent, learner, assessment, Bible and admin surfaces remain composed', async ({ page, request }, testInfo) => {
  test.skip(testInfo.project.name !== 'chromium', 'Explicit desktop and Pixel 5 viewports run in Chromium.')
  if (captureScreenshots) mkdirSync(evidenceDirectory, { recursive: true })
  const consoleErrors: string[] = []
  page.on('console', (message) => { if (message.type() === 'error') consoleErrors.push(message.text()) })

  await page.goto('/parent/get-started')
  await expect(page.getByRole('heading', { name: 'Learning made personal, safe and fun.' })).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(page.locator('.skip-link')).toBeFocused()
  expect(await page.locator('.skip-link').evaluate((element) => getComputedStyle(element).outlineStyle)).not.toBe('none')
  await page.locator('.skip-link').evaluate((element) => (element as HTMLElement).blur())
  await capture(page, 'public-get-started')

  const suffix = `${Date.now()}-${Math.random().toString(16).slice(2)}`
  const email = `visual-audit-${suffix}@example.test`
  const registered = await request.post(`${apiBase}/auth/register-parent`, {
    data: { full_name: 'Visual Audit Parent', email, password },
  })
  expect(registered.status()).toBe(201)
  const parentToken = (await registered.json() as { access_token: string }).access_token
  const parentHeaders = { Authorization: `Bearer ${parentToken}` }
  const created = await request.post(`${apiBase}/students`, {
    headers: parentHeaders,
    data: { name: 'Visual Audit Learner', grade: 5, age_group: '10-12' },
  })
  expect(created.status()).toBe(200)
  const studentId = (await created.json() as { id: number }).id
  const configured = await request.post(`${apiBase}/students/${studentId}/learner-pin`, {
    headers: parentHeaders,
    data: { parent_password: password, pin },
  })
  expect(configured.status()).toBe(200)
  const loginId = (await configured.json() as { login_id: string }).login_id

  await page.goto('/parent/sign-in')
  await page.getByLabel('Email Address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign In', exact: true }).click()
  await expect(page).toHaveURL(/\/parent\/dashboard$/)
  await capture(page, 'parent-dashboard')
  await page.getByRole('button', { name: 'Sign Out' }).click()

  await page.goto('/learner/sign-in')
  await page.getByLabel('Learner Login ID').fill(loginId)
  await page.getByLabel('Six-digit PIN', { exact: true }).fill(pin)
  await page.getByRole('button', { name: /Start Learning/ }).click()
  await expect(page).toHaveURL(/\/learner\/dashboard$/)
  await capture(page, 'learner-dashboard')

  const learnerLogin = await request.post(`${apiBase}/auth/learner/login`, {
    data: { login_id: loginId, pin },
  })
  expect(learnerLogin.status()).toBe(200)
  const learnerToken = (await learnerLogin.json() as { access_token: string }).access_token
  const generated = await request.post(`${apiBase}/revision/learner/generate`, {
    headers: { Authorization: `Bearer ${learnerToken}` },
    data: {
      request_id: `visual-audit-${suffix}`,
      term: 1,
      subject: 'Mathematics',
      strand: 'Fractions',
      difficulty: 'Easy',
      question_count: 5,
    },
  })
  expect(generated.status()).toBe(200)
  const assessmentId = (await generated.json() as { assessment_id: number }).assessment_id
  await navigateInApp(page, `/learner/practice/${assessmentId}`)
  await expect(page.getByRole('heading', { name: 'Question 1 of 5' })).toBeVisible()
  await capture(page, 'learner-assessment')

  await navigateInApp(page, '/learner/bible-learning')
  await expect(page.getByRole('heading', { name: 'Bible Learning', exact: true })).toBeVisible()
  await capture(page, 'bible-learning')

  await page.goto('/admin/sign-in')
  await page.getByLabel('Email').fill('admin@playwright.test')
  await page.getByLabel('Password').fill('PlaywrightAdmin123!')
  await page.getByRole('button', { name: 'Sign in securely' }).click()
  await expect(page).toHaveURL(/\/admin$/)
  await expect(page.getByRole('heading', { name: 'Operational overview' })).toBeVisible()
  await capture(page, 'admin-dashboard')

  expect(consoleErrors).toEqual([])
})
