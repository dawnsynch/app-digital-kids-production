import { expect, type APIRequestContext, type Page } from '@playwright/test'

const apiBase = `http://127.0.0.1:${process.env.PLAYWRIGHT_API_PORT || '8010'}`
const learnerPin = '246810'

export async function createLearnerSession(
  request: APIRequestContext,
  page: Page,
  name = 'Bible Learner',
) {
  const id = `${Date.now()}-${Math.random().toString(16).slice(2)}`
  const account = { email: `bible-parent-${id}@example.com`, password: 'SafePass123!' }
  const registered = await request.post(`${apiBase}/auth/register-parent`, {
    data: { full_name: 'Bible Parent', email: account.email, password: account.password },
  })
  expect(registered.status()).toBe(201)
  const parent = await registered.json() as { access_token: string }
  const created = await request.post(`${apiBase}/students`, {
    headers: { Authorization: `Bearer ${parent.access_token}` },
    data: { name, grade: 5, age_group: '10-12' },
  })
  expect(created.status()).toBe(200)
  const learner = await created.json() as { id: number }
  const pin = await request.post(`${apiBase}/students/${learner.id}/learner-pin`, {
    headers: { Authorization: `Bearer ${parent.access_token}` },
    data: { parent_password: account.password, pin: learnerPin },
  })
  expect(pin.ok()).toBe(true)

  await page.goto('/parent/sign-in')
  await page.getByLabel('Email Address').fill(account.email)
  await page.getByLabel('Password', { exact: true }).fill(account.password)
  await page.getByRole('button', { name: 'Sign In', exact: true }).click()
  await expect(page).toHaveURL(/\/parent\/dashboard$/)
  await page.getByRole('button', { name: 'Manage Learners' }).click()
  await page.getByRole('button', { name: `Continue as ${name}` }).click()
  for (const [index, digit] of [...learnerPin].entries()) {
    await page.getByLabel(`PIN digit ${index + 1}`).fill(digit)
  }
  await page.getByRole('button', { name: 'Start Learning' }).click()
  await expect(page).toHaveURL(/\/learner\/dashboard$/)
}

export async function openBibleLearning(page: Page) {
  if ((page.viewportSize()?.width || 1280) <= 1024) {
    await page.getByRole('button', { name: 'Open navigation' }).click()
  }
  await page.getByRole('button', { name: 'Bible Learning' }).click()
  await expect(page).toHaveURL(/\/learner\/bible-learning$/)
}
