import { expect, test, type Page } from '@playwright/test'

const learnerPin = '246810'

async function registerLearner(page: Page) {
  const unique = `${Date.now()}-${Math.random().toString(16).slice(2)}`
  const account = { name: 'MVP Parent', email: `mvp-parent-${unique}@example.com`, password: 'SafePass123!' }
  await page.goto('/parent/register')
  await page.getByLabel('Parent / Guardian Name').fill(account.name)
  await page.getByLabel('Email Address').fill(account.email)
  await page.getByLabel('Mobile Number').fill('+254 712 345 678')
  await page.getByLabel('Password', { exact: true }).fill(account.password)
  await page.getByLabel('Confirm Password', { exact: true }).fill(account.password)
  await page.getByRole('checkbox', { name: /I agree to the Terms of Use/ }).check()
  await page.getByRole('checkbox', { name: /I confirm that I am a parent/ }).check()
  await page.getByRole('button', { name: /Create Parent Account/i }).click()
  await page.getByRole('button', { name: 'Add Your First Learner' }).click()
  await page.getByLabel('Learner name').fill('MVP Learner')
  await page.getByLabel('CBC grade').selectOption('5')
  await page.getByRole('button', { name: 'Create Learner' }).click()
  const learnerCard = page.locator('.learner-choice').filter({ hasText: 'MVP Learner' })
  await learnerCard.getByRole('button', { name: 'Manage PIN' }).click()
  await page.getByLabel('Parent password').fill(account.password)
  await page.getByLabel('New six-digit learner PIN').fill(learnerPin)
  await page.getByLabel('Confirm learner PIN').fill(learnerPin)
  await page.getByRole('button', { name: 'Set or Reset PIN' }).click()
  await page.getByRole('button', { name: 'Continue as MVP Learner' }).click()
  for (const [index, digit] of [...learnerPin].entries()) await page.getByLabel(`PIN digit ${index + 1}`).fill(digit)
  await page.getByRole('button', { name: 'Start Learning' }).click()
  await expect(page).toHaveURL(/\/learner\/dashboard$/)
}

test.describe('Learner MVP experience cleanup', () => {
  test('simplifies learner navigation, blocks blank submissions and retains real learner data', async ({ page }, testInfo) => {
    await registerLearner(page)

    const sidebar = page.locator('.sidebar')
    if (testInfo.project.name === 'mobile-chrome') await page.getByRole('button', { name: 'Open navigation' }).click()
    await expect(sidebar.getByRole('button', { name: 'Settings' })).toHaveCount(0)
    await expect(sidebar.getByRole('button', { name: 'Help' })).toHaveCount(0)
    await expect(sidebar.getByRole('button', { name: 'Achievements' })).toHaveCount(0)
    await sidebar.getByRole('button', { name: 'Coding & Technology' }).click()
    await expect(page.getByRole('heading', { name: 'Coding & Technology — Coming Soon!' })).toBeVisible()
    await expect(page.locator('.coding-hero')).toHaveCount(0)
    if (process.env.CAPTURE_LEARNER_MVP_SCREENSHOTS === 'true') {
      await page.screenshot({ path: `/tmp/digital-kids-learner-mvp-coding-${testInfo.project.name}.png` })
    }
    await page.getByRole('button', { name: /Return to Dashboard/ }).click()

    if (testInfo.project.name === 'mobile-chrome') await page.getByRole('button', { name: 'Open navigation' }).click()
    await sidebar.getByRole('button', { name: 'AI Learning' }).click()
    await expect(page.getByRole('heading', { name: 'AI Learning — Coming Soon' })).toBeVisible()
    await expect(sidebar.getByRole('button', { name: 'AI Learning' })).toHaveAttribute('aria-current', 'page')
    await expect(page.getByText(/existing lessons and Practice are still available/i)).toBeVisible()
    await page.getByRole('button', { name: /Return to Dashboard/ }).click()

    const nav = testInfo.project.name === 'mobile-chrome' ? page.locator('.bottomnav') : page.locator('.sidebar')
    await nav.getByRole('button', { name: 'Practice', exact: true }).click()
    await expect(page.getByText('Choose how this lesson should be prepared')).toHaveCount(0)
    await expect(page.getByRole('radio', { name: /General AI Learning|CBC-Aligned Learning/ })).toHaveCount(0)
    await page.getByLabel('Choose your subject').selectOption('Mathematics')
    await page.getByLabel('Choose your strand').selectOption('Numbers')
    await page.getByRole('radio', { name: '5 Questions', exact: true }).click()
    await page.getByRole('button', { name: /Start Practice/ }).click()
    await page.getByLabel('Your draft answer').fill('One completed answer')
    await page.getByRole('button', { name: /Question 5, unanswered/ }).click()
    await page.getByRole('button', { name: /Review Answers/ }).click()
    await page.getByRole('button', { name: /Submit Final Answers/ }).click()
    await expect(page.getByRole('alert')).toContainText('Please answer every question before submitting')
    await expect(page.getByRole('heading', { name: 'Answers Submitted' })).toHaveCount(0)
    if (process.env.CAPTURE_LEARNER_MVP_SCREENSHOTS === 'true') {
      await page.screenshot({ path: `/tmp/digital-kids-learner-mvp-validation-${testInfo.project.name}.png`, fullPage: true })
    }
    await page.getByRole('button', { name: 'Go to Question 2' }).click()
    await expect(page.getByLabel('Your draft answer')).toBeFocused()
    for (let question = 2; question <= 5; question += 1) {
      await page.getByLabel('Your draft answer').fill(`Completed answer ${question}`)
      if (question < 5) await page.getByRole('button', { name: /Next/ }).click()
    }
    await page.getByRole('button', { name: /Review Answers/ }).click()
    page.once('dialog', (dialog) => dialog.accept())
    await page.getByRole('button', { name: /Submit Final Answers/ }).click()
    await expect(page.getByRole('heading', { name: 'Answers Submitted' })).toBeVisible()

    const profileNav = testInfo.project.name === 'mobile-chrome' ? page.locator('.bottomnav') : sidebar
    await profileNav.getByRole('button', { name: 'Profile', exact: true }).click()
    await expect(page.getByRole('heading', { name: 'MVP Learner' })).toBeVisible()
    await expect(page.getByText('Grade 5')).toBeVisible()
    await expect(page.getByText(/stars|streak|achievements|level 4/i)).toHaveCount(0)
    await page.getByRole('button', { name: /View My Progress/ }).click()
    await expect(page.getByRole('heading', { name: 'My Progress' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Learning Milestones' })).toBeVisible()
    await expect(page.getByText(/no invented points, badges or streaks/i)).toBeVisible()

    if (process.env.CAPTURE_LEARNER_MVP_SCREENSHOTS === 'true') {
      await page.screenshot({ path: `/tmp/digital-kids-learner-mvp-${testInfo.project.name}.png`, fullPage: true })
    }

    await profileNav.getByRole('button', { name: 'Profile', exact: true }).click()
    await page.getByRole('button', { name: 'Log Out' }).click()
    await expect(page).toHaveURL(/\/learner\/sign-in$/)
  })
})
