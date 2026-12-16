import { expect, test } from '@playwright/test'

import { createLearnerSession, openBibleLearning } from './helpers/learner-session'

const viewports = [
  { width: 1600, height: 900 },
  { width: 1440, height: 900 },
  { width: 1280, height: 800 },
  { width: 1024, height: 768 },
  { width: 768, height: 1024 },
  { width: 393, height: 851 },
] as const

test('restored Bible dashboard stays composed at all acceptance viewports', async ({ page, request }, testInfo) => {
  test.skip(testInfo.project.name !== 'chromium', 'One Chromium pass covers the explicit acceptance viewports.')
  const consoleErrors: string[] = []
  page.on('console', (message) => { if (message.type() === 'error') consoleErrors.push(message.text()) })

  await page.setViewportSize(viewports[0])
  await createLearnerSession(request, page, 'Visual QA Learner')
  await openBibleLearning(page)

  for (const viewport of viewports) {
    await page.setViewportSize(viewport)
    await page.waitForTimeout(350)
    await expect(page.getByRole('heading', { name: 'Bible Learning', exact: true })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Explore Bible Learning' })).toBeVisible()
    await expect(page.locator('.bible-category')).toHaveCount(6)
    const layout = await page.evaluate(() => ({
      horizontalOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
      categoryMediaContained: [...document.querySelectorAll<HTMLElement>('.bible-category')].every((card) => {
        const image = card.querySelector<HTMLElement>('.bible-category__media img')
        if (!image) return true
        const cardBox = card.getBoundingClientRect()
        const imageBox = image.getBoundingClientRect()
        return imageBox.left >= cardBox.left - 1 && imageBox.right <= cardBox.right + 1 && imageBox.top >= cardBox.top - 1 && imageBox.bottom <= cardBox.bottom + 1
      }),
    }))
    expect(layout.horizontalOverflow).toBe(false)
    expect(layout.categoryMediaContained).toBe(true)
    if (process.env.CAPTURE_BIBLE_SCREENSHOTS === 'true') {
      await page.screenshot({ path: `/tmp/digital-kids-bible-restored-${viewport.width}x${viewport.height}.png`, fullPage: true })
    }
  }
  expect(consoleErrors).toEqual([])
})
