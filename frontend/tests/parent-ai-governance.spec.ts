import { expect, test, type APIRequestContext } from '@playwright/test'
import { resolve } from 'node:path'

const apiBase = `http://127.0.0.1:${process.env.PLAYWRIGHT_API_PORT || '8010'}`
const password = 'ParentPassword123!'
const pin = '246810'

async function createHousehold(request: APIRequestContext, learnerCount = 1) {
  const suffix = `${Date.now()}-${Math.random().toString(16).slice(2)}`
  const email = `ai-governance-${suffix}@example.test`
  const registered = await request.post(`${apiBase}/auth/register-parent`, {
    data: { full_name: 'AI Governance Parent', email, password },
  })
  expect(registered.status()).toBe(201)
  const parent = await registered.json() as { access_token: string; user: { id: number } }
  const parentHeaders = { Authorization: `Bearer ${parent.access_token}` }
  const learners: Array<{ id: number; token: string }> = []
  for (let index = 0; index < learnerCount; index += 1) {
    const created = await request.post(`${apiBase}/students`, {
      headers: parentHeaders, data: { name: `Allowance Learner ${index + 1}`, grade: 5 },
    })
    expect(created.status()).toBe(200)
    const learner = await created.json() as { id: number }
    expect((await request.post(`${apiBase}/students/${learner.id}/learner-pin`, {
      headers: parentHeaders, data: { parent_password: password, pin },
    })).status()).toBe(200)
    const handoff = await request.post(`${apiBase}/students/${learner.id}/learner-handoff`, { headers: parentHeaders })
    const challenge = (await handoff.json() as { challenge: string }).challenge
    const redeemed = await request.post(`${apiBase}/auth/learner/redeem`, { data: { challenge, pin } })
    expect(redeemed.status()).toBe(200)
    learners.push({ id: learner.id, token: (await redeemed.json() as { access_token: string }).access_token })
  }
  return { email, parent, parentHeaders, learners }
}

test('parent configures household and learner AI controls and reviews usage', async ({ page, request }, testInfo) => {
  const family = await createHousehold(request)
  await page.goto('/parent/sign-in')
  await page.getByLabel('Email Address').fill(family.email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign In', exact: true }).click()
  await expect(page).toHaveURL(/\/parent\/dashboard$/)
  await page.getByRole('button', { name: 'AI Controls' }).click()
  await expect(page.getByRole('heading', { name: 'AI Learning Controls' })).toBeVisible()
  await expect(page.getByText('Allowance Learner 1')).toBeVisible()
  await page.getByLabel(/Daily household request allowance/).fill('4')
  await page.getByLabel('Reason for this change').first().fill('Family learning routine')
  await page.getByRole('button', { name: 'Save household controls' }).click()
  await expect(page.getByText('Household AI allowance saved.')).toBeVisible()
  await page.getByLabel(/Allow Bible Learning generation/).uncheck()
  await page.getByLabel('Reason for this change').nth(1).fill('Focus on saved Bible lessons')
  page.once('dialog', (dialog) => dialog.accept())
  await page.getByRole('button', { name: 'Save learner controls' }).click()
  await expect(page.getByText('Learner AI controls saved.')).toBeVisible()
  await page.screenshot({
    path: resolve('../docs/mvp1-integration/phase3d', `phase3d3-parent-ai-controls-${testInfo.project.name}.png`),
    fullPage: true,
  })
  if (testInfo.project.name === 'chromium') {
    for (const viewport of [{ width: 1600, height: 900 }, { width: 1440, height: 900 }, { width: 1024, height: 768 }]) {
      await page.setViewportSize(viewport)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
      await page.screenshot({
        path: resolve('../docs/mvp1-integration/phase3d', `phase3d3-parent-ai-controls-${viewport.width}x${viewport.height}.png`),
        fullPage: true,
      })
    }
  }
  await page.getByRole('button', { name: 'View AI usage' }).click()
  await expect(page.getByRole('heading', { name: 'Household AI Usage' })).toBeVisible()
  await expect(page.getByText('Missing cost is never shown as zero.')).toHaveCount(0)
  await page.screenshot({
    path: resolve('../docs/mvp1-integration/phase3d', `phase3d3-parent-ai-usage-${testInfo.project.name}.png`),
    fullPage: true,
  })
})

test('shared household quota is atomic and ownership remains isolated', async ({ request }) => {
  const family = await createHousehold(request, 2)
  const settingsResponse = await request.get(`${apiBase}/parent/ai/settings`, { headers: family.parentHeaders })
  expect(settingsResponse.status()).toBe(200)
  const settings = await settingsResponse.json() as { household: { version: number }; learners: Array<{ student_id: number; version: number }> }
  const limited = await request.patch(`${apiBase}/parent/ai/settings/household`, {
    headers: family.parentHeaders,
    data: { expected_version: settings.household.version, daily_generation_limit: 1,
      daily_cost_ceiling_usd: null, reason: 'Concurrent quota acceptance test' },
  })
  expect(limited.status()).toBe(200)
  const requests = family.learners.map((learner, index) => request.post(`${apiBase}/revision/learner/generate`, {
    headers: { Authorization: `Bearer ${learner.token}` },
    data: { request_id: `phase3d3-concurrent-${Date.now()}-${index}`, term: 1, subject: 'Mathematics',
      strand: 'Fractions', difficulty: 'Easy', question_count: 5 },
  }))
  const responses = await Promise.all(requests)
  expect(responses.map((response) => response.status()).sort()).toEqual([200, 429])
  const denied = responses.find((response) => response.status() === 429)
  expect((await denied?.json()).detail.code).toBe('AI_HOUSEHOLD_DAILY_LIMIT')

  const outsider = await createHousehold(request)
  const crossHousehold = await request.patch(`${apiBase}/parent/ai/settings/learners/${family.learners[0].id}`, {
    headers: outsider.parentHeaders,
    data: { expected_version: settings.learners[0].version, daily_academic_lesson_limit: 1,
      daily_practice_limit: 1, max_practice_questions: 1, allow_self_directed_generation: false,
      allow_bible_generation: false, reason: 'Must not cross household boundary' },
  })
  expect(crossHousehold.status()).toBe(404)
})
