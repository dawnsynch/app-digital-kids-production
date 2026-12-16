import { expect, test } from '@playwright/test'

import { createLearnerSession, openBibleLearning } from './helpers/learner-session'

const viewports = [1440, 1280, 768, 390] as const

for (const width of viewports) {
  test(`coding Coming Soon state stays contained at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 1000 })
    await page.goto('/coding-technology')
    await page.waitForLoadState('networkidle')
    await expect(page.getByRole('heading', { name: 'Coding & Technology — Coming Soon!' })).toBeVisible()
    await expect(page.locator('.coding-hero, .coding-continue, .tech-skill')).toHaveCount(0)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
  })

  test(`Bible catalog media stays contained at ${width}px`, async ({ page, request }) => {
    await page.setViewportSize({ width, height: 1000 })
    await createLearnerSession(request, page, `Layout Learner ${width}`)
    await openBibleLearning(page)
    await page.waitForLoadState('networkidle')

    const result = await page.evaluate(() => {
      const categoryCards = [...document.querySelectorAll<HTMLElement>('.bible-category')]
      const categoryMedia = categoryCards.map((card) => card.querySelector<HTMLElement>('img'))

      return {
        noHorizontalOverflow: document.documentElement.scrollWidth <= document.documentElement.clientWidth,
        categoryCount: categoryCards.length,
        allCategoryMediaContained: categoryMedia.every((media, index) => {
          if (!media) return true
          const m = media.getBoundingClientRect()
          const c = categoryCards[index].getBoundingClientRect()
          return m.left >= c.left - 2 && m.right <= c.right + 2 && m.top >= c.top - 2 && m.bottom <= c.bottom + 2
        }),
      }
    })

    expect(result.noHorizontalOverflow).toBe(true)
    expect(result.categoryCount).toBeGreaterThan(0)
    expect(result.allCategoryMediaContained).toBe(true)
  })
}
