import { expect, test } from '@playwright/test'

const apiBase = `http://127.0.0.1:${process.env.PLAYWRIGHT_API_PORT || '8010'}`

test('parent shares an opaque login ID and learner signs in independently', async ({ page, request }) => {
  const suffix = `${Date.now()}-${Math.random().toString(16).slice(2)}`
  const account = {
    email: `independent-parent-${suffix}@example.com`,
    password: 'SafePass123!',
  }
  const registered = await request.post(`${apiBase}/auth/register-parent`, {
    data: { full_name: 'Independent Login Parent', email: account.email, password: account.password },
  })
  expect(registered.status()).toBe(201)
  const parent = await registered.json() as { access_token: string }
  const parentHeaders = { Authorization: `Bearer ${parent.access_token}` }
  const created = await request.post(`${apiBase}/students`, {
    headers: parentHeaders,
    data: { name: 'Independent Learner', grade: 5, age_group: '10-12' },
  })
  expect(created.status()).toBe(200)
  const learner = await created.json() as { id: number }
  const configured = await request.post(`${apiBase}/students/${learner.id}/learner-pin`, {
    headers: parentHeaders,
    data: { parent_password: account.password, pin: '246810' },
  })
  expect(configured.status()).toBe(200)
  const configuredAccess = await configured.json() as { login_id: string }

  await page.goto('/parent/sign-in')
  await page.getByLabel('Email Address').fill(account.email)
  await page.getByLabel('Password', { exact: true }).fill(account.password)
  await page.getByRole('button', { name: 'Sign In', exact: true }).click()
  await expect(page).toHaveURL(/\/parent\/dashboard$/)
  await page.getByRole('button', { name: 'Manage Learners' }).click()
  await page.getByRole('button', { name: 'Manage PIN' }).click()
  const loginId = await page.getByLabel('Learner Login ID').inputValue()
  expect(loginId).toBe(configuredAccess.login_id)
  expect(loginId).toMatch(/^lk_[a-z0-9_-]{20,}$/)
  await page.getByRole('button', { name: 'Close dialog' }).click()
  await page.getByRole('button', { name: 'Sign Out' }).click()

  await page.getByRole('link', { name: 'Learner Login' }).click()
  await page.getByLabel('Learner Login ID').fill(loginId)
  await page.getByLabel('Six-digit PIN', { exact: true }).fill('246810')
  await page.getByRole('button', { name: /Start Learning/ }).click()
  await expect(page).toHaveURL(/\/learner\/dashboard$/)
  await expect(page.getByText('Independent Learner · Grade 5')).toBeVisible()

  const learnerNav = page.viewportSize()!.width <= 1024 ? page.locator('.bottomnav') : page.locator('.sidebar')
  await learnerNav.getByRole('button', { name: 'Practice', exact: true }).click()
  await expect(page).toHaveURL(/\/learner\/practice$/)
  await expect(page.getByText(/verified learner practice/i)).toBeVisible()
  await learnerNav.getByRole('button', { name: 'Home', exact: true }).click()
  await expect(page).toHaveURL(/\/learner\/dashboard$/)

  const apiSession = await request.post(`${apiBase}/auth/learner/login`, {
    data: { login_id: loginId, pin: '246810' },
  })
  expect(apiSession.status()).toBe(200)
  const oldLearnerToken = (await apiSession.json() as { access_token: string }).access_token
  const reset = await request.post(`${apiBase}/students/${learner.id}/learner-pin`, {
    headers: parentHeaders,
    data: { parent_password: account.password, pin: '135790' },
  })
  expect(reset.status()).toBe(200)
  expect((await request.get(`${apiBase}/auth/learner/me`, {
    headers: { Authorization: `Bearer ${oldLearnerToken}` },
  })).status()).toBe(401)
  expect((await request.post(`${apiBase}/auth/learner/login`, {
    data: { login_id: loginId, pin: '246810' },
  })).status()).toBe(401)
  expect((await request.post(`${apiBase}/auth/learner/login`, {
    data: { login_id: loginId, pin: '135790' },
  })).status()).toBe(200)

  if (page.viewportSize()!.width <= 1024) await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.locator('.sidebar').getByRole('button', { name: 'Practice', exact: true }).click()
  await expect(page).toHaveURL(/\/learner\/sign-in$/)
  await page.getByLabel('Learner Login ID').fill(loginId)
  await page.getByLabel('Six-digit PIN', { exact: true }).fill('135790')
  await page.getByRole('button', { name: /Start Learning/ }).click()
  await expect(page).toHaveURL(/\/learner\/practice$/)
  await expect(page.getByText(/verified learner practice/i)).toBeVisible()
})
