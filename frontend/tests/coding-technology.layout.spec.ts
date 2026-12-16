import { expect, test } from '@playwright/test'

test.describe('Coding & Technology availability', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/coding-technology')
  })

  test('direct URL exposes only the responsive Coming Soon experience', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Coding & Technology — Coming Soon!' })).toBeVisible()
    await expect(page.getByText(/preparing exciting Coding & Technology lessons/i)).toBeVisible()
    await expect(page.locator('.coding-hero, .coding-continue, .tech-skill')).toHaveCount(0)
    await expect(page.getByRole('button', { name: /Return to Dashboard/ })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
  })

  test('mobile direct URL remains usable without console errors', async ({ page }) => {
    const errors: string[] = []
    page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()) })
    await page.setViewportSize({ width: 393, height: 851 })
    await page.reload()
    await expect(page.getByRole('heading', { name: 'Coding & Technology — Coming Soon!' })).toBeVisible()
    await expect(page.getByRole('button', { name: /Return to Dashboard/ })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
    expect(errors).toEqual([])
  })
})
