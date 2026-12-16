import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

const apiBase = `http://127.0.0.1:${process.env.PLAYWRIGHT_API_PORT || '8010'}`

function account(label: string) {
  const id = `${Date.now()}-${Math.random().toString(16).slice(2)}`
  return { name: label, email: `security-${id}@example.com`, password: 'SafePass123!' }
}

async function family(request: APIRequestContext, label: string) {
  const parent = account(label)
  const registered = await request.post(`${apiBase}/auth/register-parent`, { data: { full_name: parent.name, email: parent.email, password: parent.password } })
  expect(registered.status()).toBe(201)
  const auth = await registered.json() as { access_token: string }
  const created = await request.post(`${apiBase}/students`, { headers: { Authorization: `Bearer ${auth.access_token}` }, data: { name: `${label} Learner`, grade: 5 } })
  expect(created.status()).toBe(200)
  return { parent, auth, learner: await created.json() as { id: number; name: string } }
}

async function login(page: Page, parent: ReturnType<typeof account>) {
  await page.goto('/parent/sign-in')
  await page.getByLabel('Email Address').fill(parent.email)
  await page.getByLabel('Password', { exact: true }).fill(parent.password)
  await page.getByRole('button', { name: 'Sign In', exact: true }).click()
  await expect(page).toHaveURL(/\/parent\/dashboard$/)
}

test.describe('Phase 3D-1 security and child privacy', () => {
  test('parent records guardian authorization and requests an owned export', async ({ page, request }, testInfo) => {
    const data = await family(request, 'Privacy Journey')
    await login(page, data.parent)
    await page.getByRole('button', { name: 'Privacy & Consent' }).click()
    await expect(page).toHaveURL(/\/parent\/privacy$/)
    await expect(page.getByRole('heading', { name: 'Child Privacy and Guardian Authorization' })).toBeVisible()
    await expect(page.getByText(/not independent identity or guardianship verification/i)).toBeVisible()
    await page.getByText(/I affirm that I am the learner’s parent/).click()
    await page.getByLabel('Parent password').fill(data.parent.password)
    await page.getByRole('button', { name: 'Record Authorization' }).click()
    await expect(page.getByText('Guardian authorization was recorded.')).toBeVisible()
    await page.getByLabel('Parent password').fill(data.parent.password)
    await page.getByRole('button', { name: 'Request Data Export' }).click()
    await expect(page.getByRole('button', { name: 'Download JSON' })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
    await page.screenshot({ path: `/tmp/digital-kids-phase3d1-privacy-${testInfo.project.name}.png`, fullPage: false })
  })

  test('parent reviews sessions, revokes another session and logs out all devices', async ({ page, request }, testInfo) => {
    const data = await family(request, 'Session Journey')
    await login(page, data.parent)
    await page.getByRole('button', { name: 'Security' }).click()
    await expect(page).toHaveURL(/\/parent\/security$/)
    await expect(page.getByRole('heading', { name: 'Active Sessions' })).toBeVisible()
    await expect(page.getByText('Current', { exact: true })).toBeVisible()
    await page.getByLabel('Parent password').first().fill(data.parent.password)
    await page.getByRole('button', { name: 'Revoke Session', exact: true }).click()
    await expect(page.getByText('The selected session was revoked.')).toBeVisible()
    await page.getByLabel('Parent password').first().fill(data.parent.password)
    await page.screenshot({ path: `/tmp/digital-kids-phase3d1-security-${testInfo.project.name}.png`, fullPage: false })
    await page.getByRole('button', { name: 'Log Out All Devices' }).click()
    await expect(page).toHaveURL(/\/parent\/sign-in$/)
  })

  test('password recovery is enumeration resistant and invalid tokens are safe', async ({ page, request }) => {
    const data = await family(request, 'Recovery Journey')
    await page.goto('/parent/forgot-password')
    await page.getByLabel('Email Address').fill(data.parent.email)
    await page.getByRole('button', { name: 'Send Reset Instructions' }).click()
    await expect(page.getByText(/If an eligible account exists, password reset instructions/i)).toBeVisible()
    await page.goto('/parent/reset-password?token=invalid-token-value-that-is-long-enough')
    await page.getByRole('textbox', { name: 'New Password' }).fill('AnotherSafePassword123')
    await page.getByRole('button', { name: 'Reset Password' }).click()
    await expect(page.getByRole('alert')).toContainText(/invalid or expired/i)
  })
})
