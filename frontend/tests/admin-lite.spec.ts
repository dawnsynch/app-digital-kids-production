import { expect, test } from '@playwright/test'
import { resolve } from 'node:path'

const apiBase = `http://127.0.0.1:${process.env.PLAYWRIGHT_API_PORT || '8010'}`

test('system admin signs in, sees real operations data, and logs out', async ({ page, request }, testInfo) => {
  const email = `admin-visible-parent-${testInfo.project.name}@example.test`
  const parent = await request.post(`${apiBase}/auth/register-parent`, {
    data: { full_name: `Visible Parent ${testInfo.project.name}`, email, password: 'ParentPassword123!' },
  })
  expect(parent.status()).toBe(201)

  await page.goto('/admin/sign-in')
  await page.getByLabel('Email').fill('admin@playwright.test')
  await page.getByLabel('Password').fill('PlaywrightAdmin123!')
  await page.getByRole('button', { name: 'Sign in securely' }).click()
  await expect(page).toHaveURL(/\/admin$/)
  await expect(page.getByRole('heading', { name: 'Operational overview' })).toBeVisible()
  await expect(page.locator('.admin-metrics')).toBeVisible()
  await expect(page.getByText('Estimated cost')).toBeVisible()
  await page.screenshot({
    path: resolve('../docs/mvp1-integration/phase3d', `phase3d2-admin-${testInfo.project.name}.png`),
    fullPage: true,
  })
  await page.getByRole('link', { name: 'Parents' }).click()
  await page.getByPlaceholder('Search parents').fill(email)
  await page.getByRole('button', { name: 'Search' }).click()
  await expect(page.getByText(email)).toBeVisible()
  await page.getByRole('button', { name: 'Secure logout' }).click()
  await expect(page).toHaveURL(/\/admin\/sign-in$/)
})

test('parent credentials cannot enter the admin portal', async ({ page, request }, testInfo) => {
  const email = `non-admin-${testInfo.project.name}@example.test`
  await request.post(`${apiBase}/auth/register-parent`, {
    data: { full_name: 'Non Admin Parent', email, password: 'ParentPassword123!' },
  })
  await page.goto('/admin/sign-in')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill('ParentPassword123!')
  await page.getByRole('button', { name: 'Sign in securely' }).click()
  await expect(page.getByRole('alert')).toContainText('requires an authorized system administrator')
})
