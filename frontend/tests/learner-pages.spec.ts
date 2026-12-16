import { expect, test } from '@playwright/test'

test.describe('Learner MVP route protection', () => {
  for (const route of ['/profile', '/achievements', '/help', '/settings']) {
    test(`${route} does not expose an unfinished learner page`, async ({ page }) => {
      await page.goto(route)
      await expect(page).toHaveURL(/\/learner\/sign-in$/)
      await expect(page.getByRole('heading', { name: /Learner (Login|Sign In)/ })).toBeVisible()
    })
  }

  test('Coding & Technology direct route is a safe public Coming Soon state', async ({ page }) => {
    await page.goto('/coding-technology')
    await expect(page.getByRole('heading', { name: 'Coding & Technology — Coming Soon!' })).toBeVisible()
    await expect(page.locator('.coding-hero')).toHaveCount(0)
  })

  test('progress requires an authenticated learner session', async ({ page }) => {
    await page.goto('/progress')
    await expect(page).toHaveURL(/\/learner\/sign-in$/)
    await expect(page.getByText(/sign in.*continue|session.*required/i).first()).toBeVisible()
  })

  test('existing public Kito sidebar interaction still works', async ({ page, isMobile }) => {
    test.skip(isMobile, 'The full sidebar is intentionally replaced by mobile navigation.')
    await page.goto('/')
    await page.getByRole('button', { name: 'Chat with Kito' }).click()
    await expect(page.getByRole('dialog', { name: 'Kito chat' })).toBeVisible()
  })
})
