import { expect, test } from '@playwright/test'

import { createLearnerSession, openBibleLearning } from './helpers/learner-session'

test.describe('Phase 4C-2 Bible Learning integration', () => {
  test.beforeEach(async ({ request, page }) => createLearnerSession(request, page))

  test('loads authoritative categories and completes generation-to-quiz navigation', async ({ page }, testInfo) => {
    const consoleErrors: string[] = []
    page.on('console', (message) => { if (message.type() === 'error') consoleErrors.push(message.text()) })
    await openBibleLearning(page)
    await expect(page.getByRole('heading', { name: 'Bible Learning', exact: true })).toBeVisible()
    await expect(page.locator('.bible-category')).toHaveCount(6)
    await expect(page.getByRole('heading', { name: 'Bible Stories' })).toBeVisible()
    await expect(page.getByText('No saved lessons yet')).toBeVisible()
    if (process.env.CAPTURE_BIBLE_SCREENSHOTS === 'true') {
      await page.screenshot({ path: `/tmp/digital-kids-phase4c2-home-${testInfo.project.name}.png`, fullPage: true })
    }

    await page.getByRole('button', { name: 'View Topics' }).first().click()
    await expect(page.getByRole('listitem').filter({ hasText: '1 Samuel 17:1-58' })).toBeVisible()
    await page.getByRole('button', { name: 'Generate Lesson' }).first().click()
    await expect(page).toHaveURL(/\/learner\/bible\/\d+$/)
    await expect(page.getByText('AI-generated paraphrase and explanation')).toBeVisible()
    await expect(page.getByText(/reflections are not submitted or marked/i)).toBeVisible()
    await expect(page.locator('body')).not.toContainText('expected_answer')
    await page.getByRole('button', { name: 'Start Bible Quiz' }).click()
    await expect(page).toHaveURL(/\/learner\/practice\/\d+$/)
    await expect(page.getByRole('heading', { name: /Question 1 of 5/ })).toBeVisible()
    await page.getByRole('button', { name: 'Exit Practice' }).click()
    await expect(page).toHaveURL(/\/learner\/bible\/\d+$/)
    expect(consoleErrors).toEqual([])

    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)
    expect(overflow).toBe(false)
    if (process.env.CAPTURE_BIBLE_SCREENSHOTS === 'true') {
      await page.screenshot({ path: `/tmp/digital-kids-phase4c2-${testInfo.project.name}.png`, fullPage: true })
    }
  })

  test('reopens saved lessons without creating another assessment', async ({ page }) => {
    await openBibleLearning(page)
    await page.getByRole('button', { name: 'View Topics' }).first().click()
    await page.getByRole('button', { name: 'Generate Lesson' }).first().click()
    await expect(page).toHaveURL(/\/learner\/bible\/\d+$/)
    const lessonUrl = page.url()
    await page.getByRole('button', { name: 'Back to Bible Learning' }).click()
    await expect(page.getByRole('heading', { name: 'My Bible Learning', exact: true })).toBeVisible()
    await page.getByRole('button', { name: 'Open Lesson' }).first().click()
    await expect(page).toHaveURL(lessonUrl)
    await expect(page.getByRole('button', { name: 'Start Bible Quiz' })).toBeVisible()
  })

  test('switches authoritative topic panels and creates independent linked assessments', async ({ page }, testInfo) => {
    await openBibleLearning(page)
    const storiesCard = page.locator('.bible-category').filter({ has: page.getByRole('heading', { name: 'Bible Stories' }) })
    await storiesCard.getByRole('button', { name: 'View Topics' }).click()
    const topicPanel = page.locator('.bible-topics')
    await expect(topicPanel.getByText('Bible Stories', { exact: true })).toBeVisible()
    await expect(topicPanel.getByRole('heading', { name: 'David and Goliath' })).toBeVisible()
    await expect(topicPanel.getByRole('heading', { name: 'Choose a curated topic' })).toBeFocused()
    const viewport = page.viewportSize()
    await expect.poll(async () => (await topicPanel.boundingBox())?.y ?? Number.POSITIVE_INFINITY).toBeLessThan(viewport?.height || 900)

    const jesusCard = page.locator('.bible-category').filter({ has: page.getByRole('heading', { name: 'Life and Teachings of Jesus' }) })
    await jesusCard.getByRole('button', { name: 'View Topics' }).click()
    await expect(topicPanel.getByText('Life and Teachings of Jesus', { exact: true })).toBeVisible()
    await expect(topicPanel.getByRole('heading', { name: 'The Good Samaritan' })).toBeVisible()
    await expect(topicPanel.getByRole('heading', { name: 'David and Goliath' })).toHaveCount(0)
    if (process.env.CAPTURE_BIBLE_SCREENSHOTS === 'true') {
      await page.screenshot({ path: `/tmp/digital-kids-bible-remediation-topics-${testInfo.project.name}.png`, fullPage: true })
    }

    await topicPanel.locator('.bible-topic').filter({ has: page.getByRole('heading', { name: 'The Good Samaritan' }) }).getByRole('button', { name: 'Generate Lesson' }).click()
    await expect(page).toHaveURL(/\/learner\/bible\/\d+$/)
    const firstLessonUrl = page.url()
    const firstAssessmentId = firstLessonUrl.split('/').pop()
    await expect(page.getByRole('heading', { name: 'Learning from The Good Samaritan' })).toBeVisible()
    await page.getByRole('button', { name: 'Start Bible Quiz' }).click()
    await expect(page).toHaveURL(new RegExp(`/learner/practice/${firstAssessmentId}$`))
    await expect(page.getByText(/main event or teaching in The Good Samaritan/)).toBeVisible()
    await page.getByRole('button', { name: 'Next' }).click()
    await expect(page.getByText(/Describe one important detail, action, or teaching from The Good Samaritan/)).toBeVisible()
    if (process.env.CAPTURE_BIBLE_SCREENSHOTS === 'true') {
      await page.screenshot({ path: `/tmp/digital-kids-bible-distinct-questions-${testInfo.project.name}.png`, fullPage: false })
    }

    await page.getByRole('button', { name: 'Exit Practice' }).click()
    await page.getByRole('button', { name: 'Back to Bible Learning' }).click()
    await storiesCard.getByRole('button', { name: 'View Topics' }).click()
    await topicPanel.locator('.bible-topic').filter({ has: page.getByRole('heading', { name: 'David and Goliath' }) }).getByRole('button', { name: 'Generate Lesson' }).click()
    await expect(page).toHaveURL(/\/learner\/bible\/\d+$/)
    const secondLessonUrl = page.url()
    expect(secondLessonUrl).not.toBe(firstLessonUrl)
    await page.getByRole('button', { name: 'Start Bible Quiz' }).click()
    await expect(page.getByText(/main event or teaching in David and Goliath/)).toBeVisible()

    await page.getByRole('button', { name: 'Exit Practice' }).click()
    await page.getByRole('button', { name: 'Back to Bible Learning' }).click()
    await page.locator('.bible-history-card').filter({ hasText: 'Learning from The Good Samaritan' }).getByRole('button', { name: 'Open Lesson' }).click()
    await expect(page).toHaveURL(firstLessonUrl)
    await expect(page.getByRole('heading', { name: 'Learning from The Good Samaritan' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Start Bible Quiz' })).toBeVisible()
  })
})
