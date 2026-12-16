import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

const apiBase = 'http://127.0.0.1:8010'
const learnerPin = '246810'

function uniqueAccount(label: string) {
  const id = `${Date.now()}-${Math.random().toString(16).slice(2)}`
  return { name: label, email: `${label.toLowerCase().replace(/\s+/g, '-')}-${id}@example.com`, password: 'SafePass123!' }
}

async function family(request: APIRequestContext, label: string) {
  const account = uniqueAccount(label)
  const registered = await request.post(`${apiBase}/auth/register-parent`, { data: { full_name: account.name, email: account.email, password: account.password } })
  expect(registered.status()).toBe(201)
  const parent = await registered.json() as { access_token: string }
  const parentHeaders = { Authorization: `Bearer ${parent.access_token}` }
  const created = await request.post(`${apiBase}/students`, { headers: parentHeaders, data: { name: `${label} Learner`, grade: 5 } })
  expect(created.status()).toBe(200)
  const learner = await created.json() as { id: number; name: string }
  expect((await request.post(`${apiBase}/students/${learner.id}/learner-pin`, { headers: parentHeaders, data: { parent_password: account.password, pin: learnerPin } })).status()).toBe(200)
  const handoff = await request.post(`${apiBase}/students/${learner.id}/learner-handoff`, { headers: parentHeaders })
  const challenge = (await handoff.json() as { challenge: string }).challenge
  const redeemed = await request.post(`${apiBase}/auth/learner/redeem`, { data: { challenge, pin: learnerPin } })
  const learnerAuth = await redeemed.json() as { access_token: string }
  return { account, learner, parentHeaders, learnerHeaders: { Authorization: `Bearer ${learnerAuth.access_token}` } }
}

async function publishAssignment(request: APIRequestContext, owner: Awaited<ReturnType<typeof family>>, title: string) {
  const created = await request.post(`${apiBase}/parent/assignments`, {
    headers: owner.parentHeaders,
    data: { request_id: `create_${crypto.randomUUID().replace(/-/g, '')}`, student_id: owner.learner.id, term: 1, subject: 'Mathematics', strand: 'Fractions', difficulty: 'Medium', question_count: 5, title, instructions: 'Answer every question and show your working.' },
  })
  expect(created.status()).toBe(201)
  const draft = await created.json() as { id: number; version: number }
  const published = await request.post(`${apiBase}/parent/assignments/${draft.id}/publish`, {
    headers: owner.parentHeaders,
    data: { request_id: `publish_${crypto.randomUUID().replace(/-/g, '')}`, expected_version: draft.version },
  })
  expect(published.status()).toBe(200)
  return await published.json() as { id: number; version: number; assessment_id: number }
}

async function loginParent(page: Page, account: ReturnType<typeof uniqueAccount>) {
  await page.goto('/parent/sign-in')
  await page.getByLabel('Email Address').fill(account.email)
  await page.getByLabel('Password', { exact: true }).fill(account.password)
  await page.getByRole('button', { name: 'Sign In', exact: true }).click()
  await expect(page).toHaveURL(/\/parent\/dashboard$/)
}

async function switchToLearner(page: Page, learnerName: string) {
  await page.getByRole('button', { name: /Manage Learners|Learners/ }).click()
  await page.getByRole('button', { name: `Continue as ${learnerName}` }).click()
  for (const [index, digit] of [...learnerPin].entries()) await page.getByLabel(`PIN digit ${index + 1}`).fill(digit)
  await page.getByRole('button', { name: 'Start Learning' }).click()
  await expect(page).toHaveURL(/\/learner\/dashboard$/)
}

async function openAssignments(page: Page, mobile: boolean) {
  if (mobile) await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.locator('.sidebar').getByRole('button', { name: 'Assignments', exact: true }).click()
  await expect(page).toHaveURL(/\/learner\/assignments$/)
}

async function spaGoto(page: Page, path: string) {
  await page.evaluate((nextPath) => {
    window.history.pushState({}, '', nextPath)
    window.dispatchEvent(new PopStateEvent('popstate'))
  }, path)
}

test.describe('Phase 3C-2 learner assignment execution', () => {
  test('learner starts, continues, submits and views parent-released feedback', async ({ page, request }, testInfo) => {
    test.setTimeout(60000)
    const consoleErrors: string[] = []
    page.on('console', (message) => { if (message.type() === 'error') consoleErrors.push(message.text()) })
    const owner = await family(request, 'Learner Assignment Journey')
    const assignment = await publishAssignment(request, owner, 'Fractions From Parent')

    await loginParent(page, owner.account)
    await switchToLearner(page, owner.learner.name)
    await openAssignments(page, testInfo.project.name === 'mobile-chrome')
    await expect(page.getByRole('heading', { name: 'Fractions From Parent' })).toBeVisible()
    await page.getByRole('button', { name: 'Start Assignment' }).click()
    await expect(page.getByRole('heading', { name: 'Fractions From Parent' })).toBeVisible()
    await expect(page.getByText('Answer every question and show your working.')).toBeVisible()
    await page.getByRole('button', { name: 'Start Assignment' }).click()
    await expect(page).toHaveURL(new RegExp(`/learner/practice/${assignment.assessment_id}$`))
    await expect(page.getByText('Assignment: Fractions From Parent')).toBeVisible()
    await spaGoto(page, `/learner/assignments/${assignment.id}`)
    await page.getByRole('button', { name: 'Continue Assignment' }).click()
    await expect(page).toHaveURL(new RegExp(`/learner/practice/${assignment.assessment_id}$`))

    for (let question = 1; question <= 5; question += 1) {
      await page.getByLabel('Your draft answer').fill(`Assignment response ${question}`)
      if (question < 5) await page.getByRole('button', { name: /Next/ }).click()
    }
    await page.getByRole('button', { name: /Review Answers/ }).click()
    page.once('dialog', (dialog) => dialog.accept())
    await page.getByRole('button', { name: /Submit Final Answers/ }).click()
    await expect(page.getByRole('heading', { name: 'Answers Submitted' })).toBeVisible()
    await expect(page.getByText('Assignment: Fractions From Parent')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Back to Assignments' })).toBeVisible()

    await page.getByRole('button', { name: 'Parent Sign In to Review' }).click()
    await page.getByLabel('Email Address').fill(owner.account.email)
    await page.getByLabel('Password', { exact: true }).fill(owner.account.password)
    await page.getByRole('button', { name: 'Sign In', exact: true }).click()
    await expect(page).toHaveURL(/\/parent\/dashboard$/)
    await spaGoto(page, `/parent/assessments/${assignment.assessment_id}`)
    await expect(page.getByText('Submitted learner answers are read-only.')).toBeVisible()
    await page.getByRole('button', { name: 'Start AI Marking' }).click()
    await expect(page.getByRole('heading', { name: 'Marking Result' })).toBeVisible()
    await page.getByRole('button', { name: 'Confirm Parent Review' }).click()
    page.once('dialog', (dialog) => dialog.accept())
    await page.getByRole('button', { name: 'Release to Learner' }).click()
    await expect(page.getByText('Results released to this learner.')).toBeVisible()

    await page.getByRole('button', { name: 'Dashboard' }).click()
    await switchToLearner(page, owner.learner.name)
    await openAssignments(page, testInfo.project.name === 'mobile-chrome')
    await page.getByRole('button', { name: 'View Feedback' }).click()
    await expect(page.getByRole('heading', { name: 'Fractions From Parent' })).toBeVisible()
    await page.getByRole('button', { name: 'View Feedback' }).click()
    await expect(page.getByRole('heading', { name: 'Released Feedback' })).toBeVisible()
    await expect(page.getByText('Assignment: Fractions From Parent')).toBeVisible()

    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
    await expect(page.locator('vite-error-overlay')).toHaveCount(0)
    expect(consoleErrors).toEqual([])
    await page.screenshot({ path: `/tmp/digital-kids-phase3c2-${testInfo.project.name}.png`, fullPage: false })
  })

  test('ownership and cancelled lifecycle remain server-authoritative', async ({ request }) => {
    const owner = await family(request, 'Assignment Security Owner')
    const intruder = await family(request, 'Assignment Security Intruder')
    const assignment = await publishAssignment(request, owner, 'Private Family Assignment')
    expect((await request.get(`${apiBase}/learner/assignments/${assignment.id}`, { headers: intruder.learnerHeaders })).status()).toBe(404)
    expect((await request.post(`${apiBase}/learner/assignments/${assignment.id}/start`, { headers: intruder.learnerHeaders, data: { request_id: `start_${crypto.randomUUID().replace(/-/g, '')}` } })).status()).toBe(404)
    const cancelled = await request.post(`${apiBase}/parent/assignments/${assignment.id}/cancel`, { headers: owner.parentHeaders, data: { request_id: `cancel_${crypto.randomUUID().replace(/-/g, '')}`, expected_version: assignment.version } })
    expect(cancelled.status()).toBe(200)
    expect((await request.post(`${apiBase}/learner/assignments/${assignment.id}/start`, { headers: owner.learnerHeaders, data: { request_id: `start_${crypto.randomUUID().replace(/-/g, '')}` } })).status()).toBe(409)
  })
})
