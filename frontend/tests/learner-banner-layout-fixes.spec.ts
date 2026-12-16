import { expect, test } from '@playwright/test'

import { createLearnerSession, openBibleLearning } from './helpers/learner-session'

const viewports = [1440, 1280, 768, 390] as const

type Box = { top: number; right: number; bottom: number; left: number }

const overlaps = (a: Box, b: Box) =>
  a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top

for (const width of viewports) {
  test(`coding artwork stays separated and contained at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 1000 })
    await page.goto('/coding-technology')
    await page.waitForLoadState('networkidle')

    const result = await page.evaluate(() => {
      const box = (selector: string) => {
        const rect = document.querySelector<HTMLElement>(selector)!.getBoundingClientRect()
        return { top: rect.top, right: rect.right, bottom: rect.bottom, left: rect.left }
      }
      const card = box('.coding-continue')
      const body = box('.coding-continue__body')
      const media = box('.coding-continue__visual')
      const progress = box('.coding-continue__bar')
      const hero = box('.coding-hero')
      const heroArt = document.querySelector<HTMLElement>('.coding-hero__art')!.getBoundingClientRect()
      const skillCards = [...document.querySelectorAll<HTMLElement>('.tech-skill')]
      const skillArt = [...document.querySelectorAll<HTMLElement>('.tech-skill__art')]

      return {
        card,
        body,
        media,
        progress,
        hero,
        heroArt: { top: heroArt.top, right: heroArt.right, bottom: heroArt.bottom, left: heroArt.left, width: heroArt.width },
        noHorizontalOverflow: document.documentElement.scrollWidth <= document.documentElement.clientWidth,
        allSkillArtContained: skillArt.every((art, index) => {
          const a = art.getBoundingClientRect()
          const c = skillCards[index].getBoundingClientRect()
          return a.left >= c.left - 2 && a.right <= c.right + 2 && a.top >= c.top - 2 && a.bottom <= c.bottom + 2
        }),
      }
    })

    expect(result.noHorizontalOverflow).toBe(true)
    expect(result.allSkillArtContained).toBe(true)
    expect(result.progress.left).toBeGreaterThanOrEqual(result.body.left)
    expect(result.progress.right).toBeLessThanOrEqual(result.body.right + 1)
    expect(overlaps(result.body, result.media)).toBe(false)
    expect(result.media.right).toBeLessThanOrEqual(result.card.right + 1)
    expect(result.media.bottom).toBeLessThanOrEqual(result.card.bottom + 1)
    if (result.heroArt.width > 0) {
      expect(result.heroArt.right).toBeLessThanOrEqual(result.hero.right + 1)
      expect(result.heroArt.bottom).toBeLessThanOrEqual(result.hero.bottom + 1)
    }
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
