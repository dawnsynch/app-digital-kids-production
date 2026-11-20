import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

const apiBase = 'http://127.0.0.1:8010'
const learnerPin = '246810'

function uniqueAccount(label: string) {
  const id = `${Date.now()}-${Math.random().toString(16).slice(2)}`
  return { name: label, email: `${label.toLowerCase().replace(/\s+/g, '-')}-${id}@example.com`, password: 'SafePass123!' }
}

async function parentFamily(request: APIRequestContext, label: string) {
  const account = uniqueAccount(label)
  const registered = await request.post(`${apiBase}/auth/register-parent`, { data: { full_name: account.name, email: account.email, password: account.password } })
  expect(registered.status()).toBe(201)
  const auth = await registered.json() as { access_token: string }
  const headers = { Authorization: `Bearer ${auth.access_token}` }
  const created = await request.post(`${apiBase}/students`, { headers, data: { name: `${label} Learner`, grade: 5 } })
  expect(created.status()).toBe(200)
  return { account, auth, headers, learner: await created.json() as { id: number; name: string } }
}

async function loginParent(page: Page, account: ReturnType<typeof uniqueAccount>) {
  await page.goto('/parent/sign-in')
  await page.getByLabel('Email Address').fill(account.email)
  await page.getByLabel('Password', { exact: true }).fill(account.password)
  await page.getByRole('button', { name: /^Sign In/ }).click()
  await expect(page).toHaveURL(/\/parent\/dashboard$/)
}

async function spaGoto(page: Page, path: string) {
  await page.evaluate((nextPath) => {
    window.history.pushState({}, '', nextPath)
    window.dispatchEvent(new PopStateEvent('popstate'))
  }, path)
}

function draftPayload(studentId: number, title: string) {
  return {
    request_id: `create_${crypto.randomUUID().replace(/-/g, '')}`,
    student_id: studentId, term: 1, subject: 'Mathematics', strand: 'Fractions', difficulty: 'Medium',
    question_count: 5, title, instructions: 'Show your working clearly.',
  }
}

async function createDraft(request: APIRequestContext, family: Awaited<ReturnType<typeof parentFamily>>, title: string) {
  const response = await request.post(`${apiBase}/parent/assignments`, { headers: family.headers, data: draftPayload(family.learner.id, title) })
  expect(response.status()).toBe(201)
  return await response.json() as { id: number; version: number }
}

async function publishDraft(request: APIRequestContext, family: Awaited<ReturnType<typeof parentFamily>>, draft: { id: number; version: number }) {
  const response = await request.post(`${apiBase}/parent/assignments/${draft.id}/publish`, {
    headers: family.headers,
    data: { request_id: `publish_${crypto.randomUUID().replace(/-/g, '')}`, expected_version: draft.version },
  })
  expect(response.status()).toBe(200)
  return await response.json() as { id: number; version: number; assessment_id: number }
}

test.describe('Phase 3B-2 parent assignment management', () => {
  test('parent creates, edits, publishes, edits published fields and cancels an assignment', async ({ page, request }, testInfo) => {
    const consoleErrors: string[] = []
    page.on('console', (message) => { if (message.type() === 'error') consoleErrors.push(message.text()) })
    const family = await parentFamily(request, 'Assignment Journey')
    await loginParent(page, family.account)
    await page.getByRole('button', { name: 'Assignments' }).click()
    await expect(page).toHaveURL(/\/parent\/assignments$/)
    await page.getByRole('button', { name: 'Create Assignment' }).first().click()
    await page.getByLabel(/^Assignment title/).fill('Fractions Week One')
    await page.getByLabel(/^Subject/).selectOption('Mathematics')
    await page.getByLabel(/^Topic \/ strand/).selectOption('Fractions')
    await page.getByLabel(/^Difficulty/).selectOption('Medium')
    await page.getByLabel(/^Question count/).selectOption('5')
    await page.getByLabel(/^Instructions/).fill('Complete all questions and show your working.')
    await page.getByRole('button', { name: 'Save Draft' }).click()
    await expect(page.getByText('Draft saved. No questions have been generated yet.')).toBeVisible()
    await page.getByRole('button', { name: 'Edit Assignment' }).click()
    await page.getByLabel(/^Assignment title/).fill('Updated Fractions Week One')
    await page.getByRole('button', { name: 'Save Changes' }).click()
    await expect(page.getByRole('heading', { name: 'Updated Fractions Week One' })).toBeVisible()

    await page.getByRole('button', { name: 'Publish Assignment' }).click()
    const publishDialog = page.getByRole('dialog', { name: 'Publish this assignment?' })
    await expect(publishDialog).toBeVisible()
    await publishDialog.getByRole('button', { name: 'Publish and Generate Questions' }).click()
    await expect(page.getByText('Published', { exact: true })).toBeVisible()
    await expect(page.getByText(/Assessment #/)).toBeVisible()

    await page.getByRole('button', { name: 'Edit Assignment' }).click()
    await expect(page.getByLabel(/^Subject/)).toBeDisabled()
    await page.getByLabel(/^Assignment title/).fill('Published Fractions Practice')
    await page.getByRole('button', { name: 'Save Changes' }).click()
    await expect(page.getByRole('heading', { name: 'Published Fractions Practice' })).toBeVisible()

    await page.getByRole('button', { name: 'Cancel Assignment' }).click()
    const cancelDialog = page.getByRole('dialog', { name: 'Cancel this assignment?' })
    await cancelDialog.getByLabel(/Reason/).fill('Family schedule changed')
    await cancelDialog.getByRole('button', { name: 'Cancel Assignment' }).click()
    await expect(page.getByText('Cancelled', { exact: true })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Cancel Assignment' })).toHaveCount(0)

    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
    await expect(page).toHaveTitle(/Digital Kids/i)
    await expect(page.locator('vite-error-overlay')).toHaveCount(0)
    expect(consoleErrors).toEqual([])
    await page.screenshot({ path: `/tmp/digital-kids-phase3b2-${testInfo.project.name}.png`, fullPage: false })
  })

  test('submitted assignment cannot be cancelled and links to assessment review', async ({ page, request }) => {
    const family = await parentFamily(request, 'Submitted Assignment')
    await request.post(`${apiBase}/students/${family.learner.id}/learner-pin`, { headers: family.headers, data: { parent_password: family.account.password, pin: learnerPin } })
    const handoff = await request.post(`${apiBase}/students/${family.learner.id}/learner-handoff`, { headers: family.headers })
    const challenge = (await handoff.json() as { challenge: string }).challenge
    const redeemed = await request.post(`${apiBase}/auth/learner/redeem`, { data: { challenge, pin: learnerPin } })
    const learnerAuth = await redeemed.json() as { access_token: string }
    const learnerHeaders = { Authorization: `Bearer ${learnerAuth.access_token}` }
    const published = await publishDraft(request, family, await createDraft(request, family, 'Submitted work'))
    const assessmentResponse = await request.get(`${apiBase}/revision/learner/${published.assessment_id}`, { headers: learnerHeaders })
    const assessment = await assessmentResponse.json() as { questions: Array<{ id: number }> }
    const submitted = await request.post(`${apiBase}/revision/learner/${published.assessment_id}/submit`, {
      headers: learnerHeaders,
      data: { request_id: `submit_${crypto.randomUUID().replace(/-/g, '')}`, answers: assessment.questions.map((question) => ({ question_id: question.id, answer: 'A complete learner response' })) },
    })
    expect(submitted.status()).toBe(200)

    await loginParent(page, family.account)
    await spaGoto(page, `/parent/assignments/${published.id}`)
    await expect(page.getByText('Submitted', { exact: true })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Cancel Assignment' })).toHaveCount(0)
    await expect(page.getByRole('button', { name: 'Open Assessment Review' })).toBeVisible()
  })

  test('cross-parent assignment access is concealed', async ({ page, request }) => {
    const owner = await parentFamily(request, 'Assignment Owner')
    const other = await parentFamily(request, 'Assignment Other')
    const draft = await createDraft(request, owner, 'Private Assignment')
    await loginParent(page, other.account)
    await spaGoto(page, `/parent/assignments/${draft.id}`)
    await expect(page.getByRole('alert')).toContainText(/not available to your parent account/i)
    await expect(page.getByText('Private Assignment')).toHaveCount(0)
  })

  test('learner session cannot open parent assignment management', async ({ page, request }) => {
    const family = await parentFamily(request, 'Learner Boundary')
    await request.post(`${apiBase}/students/${family.learner.id}/learner-pin`, { headers: family.headers, data: { parent_password: family.account.password, pin: learnerPin } })
    await loginParent(page, family.account)
    await page.getByRole('button', { name: 'Manage Learners' }).click()
    await page.getByRole('button', { name: `Continue as ${family.learner.name}` }).click()
    for (const [index, digit] of [...learnerPin].entries()) await page.getByLabel(`PIN digit ${index + 1}`).fill(digit)
    await page.getByRole('button', { name: 'Start Learning' }).click()
    await expect(page).toHaveURL(/\/learner\/dashboard$/)
    await spaGoto(page, '/parent/assignments')
    await expect(page.getByRole('heading', { name: 'Parent access required' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Assignments' })).toHaveCount(0)
  })

  test('directory applies server filters and cursor pagination', async ({ page, request }) => {
    const family = await parentFamily(request, 'Assignment Paging')
    for (let index = 0; index < 9; index += 1) await createDraft(request, family, `Paged Assignment ${index + 1}`)
    await loginParent(page, family.account)
    await page.getByRole('button', { name: 'Assignments' }).click()
    await expect(page.locator('.assignment-card')).toHaveCount(8)
    await page.getByRole('button', { name: 'Load More Assignments' }).click()
    await expect(page.locator('.assignment-card')).toHaveCount(9)
    await page.getByLabel(/^Status/).selectOption('assigned')
    await expect(page.getByRole('heading', { name: 'No assignments found' })).toBeVisible()
    await expect(page).toHaveURL(/status=assigned/)
  })

  test('known generation failure offers a new safe retry and stale edit offers reload', async ({ page, request }) => {
    const family = await parentFamily(request, 'Assignment Recovery')
    const draft = await createDraft(request, family, 'Recovery Assignment')
    await loginParent(page, family.account)
    await spaGoto(page, `/parent/assignments/${draft.id}`)
    const publishIds: string[] = []
    let failPublish = true
    await page.route(`**/api/parent/assignments/${draft.id}/publish`, async (route) => {
      publishIds.push((route.request().postDataJSON() as { request_id: string }).request_id)
      if (failPublish) {
        failPublish = false
        await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Questions could not be generated safely. Please try again.' }) })
      } else await route.fallback()
    })
    await page.getByRole('button', { name: 'Publish Assignment' }).click()
    await page.getByRole('dialog').getByRole('button', { name: 'Publish and Generate Questions' }).click()
    await expect(page.getByRole('alert')).toContainText(/could not be generated safely/i)
    await page.getByRole('button', { name: 'Retry Publishing' }).click()
    await page.getByRole('dialog').getByRole('button', { name: 'Start New Publish Attempt' }).click()
    await expect(page.getByText('Published', { exact: true })).toBeVisible()
    expect(publishIds[1]).not.toBe(publishIds[0])

    await page.getByRole('button', { name: 'Edit Assignment' }).click()
    await page.route(`**/api/parent/assignments/${draft.id}`, async (route) => {
      if (route.request().method() === 'PATCH') await route.fulfill({ status: 409, contentType: 'application/json', body: JSON.stringify({ detail: 'Assignment changed' }) })
      else await route.fallback()
    })
    await page.getByLabel(/^Assignment title/).fill('Stale overwrite')
    await page.getByRole('button', { name: 'Save Changes' }).click()
    await expect(page.getByRole('button', { name: 'Reload Latest' })).toBeVisible()
  })

  test('assignment directory stays responsive at desktop, tablet and mobile widths', async ({ page, request }) => {
    const family = await parentFamily(request, 'Assignment Responsive')
    await createDraft(request, family, 'Responsive Assignment')
    await loginParent(page, family.account)
    await page.getByRole('button', { name: 'Assignments' }).click()
    for (const viewport of [{ width: 1440, height: 900 }, { width: 1280, height: 800 }, { width: 768, height: 900 }, { width: 390, height: 844 }]) {
      await page.setViewportSize(viewport)
      await expect(page.getByRole('heading', { name: 'Assignments', exact: true })).toBeVisible()
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
    }
  })
})
