import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiClient } from './client'

afterEach(() => vi.unstubAllGlobals())

describe('ApiClient authentication failures', () => {
  it('clears an established session on 401', async () => {
    const client = new ApiClient('/api')
    const onFailure = vi.fn()
    client.setAccessToken('secret-token')
    client.setAuthenticationFailureHandler(onFailure)
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Expired' }), { status: 401, headers: { 'Content-Type': 'application/json' } })))

    await expect(client.currentUser()).rejects.toEqual(expect.objectContaining({ status: 401 }))
    expect(onFailure).toHaveBeenCalledOnce()
  })

  it('keeps an established session on 403', async () => {
    const client = new ApiClient('/api')
    const onFailure = vi.fn()
    client.setAccessToken('secret-token')
    client.setAuthenticationFailureHandler(onFailure)
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Forbidden' }), { status: 403, headers: { 'Content-Type': 'application/json' } })))

    await expect(client.listStudents()).rejects.toEqual(expect.objectContaining({ status: 403 }))
    expect(onFailure).not.toHaveBeenCalled()
  })
})

describe('ApiClient progress contracts', () => {
  it('uses token-derived learner progress URLs and serializes filters', async () => {
    const client = new ApiClient('/api')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [], next_cursor: null }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    await client.learnerProgressHistory({ subject: 'Mathematics', term: 2 }, 'opaque', 20)
    expect(fetchMock).toHaveBeenCalledWith('/api/progress/learner/assessments?subject=Mathematics&term=2&cursor=opaque&limit=20', expect.any(Object))
  })

  it('keeps the owned learner id in every parent progress URL', async () => {
    const client = new ApiClient('/api')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ scope: {}, items: [], data_quality: {} }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    await client.parentSubjectPerformance(42)
    expect(fetchMock).toHaveBeenCalledWith('/api/progress/parent/learners/42/subjects', expect.any(Object))
  })
})

describe('ApiClient parent dashboard contract', () => {
  it('serializes the selected learner and bounded review cursor', async () => {
    const client = new ApiClient('/api')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({}), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    await client.parentDashboard({ studentId: 42, reviewCursor: 'opaque', reviewLimit: 5, recentLimit: 4 })
    expect(fetchMock).toHaveBeenCalledWith('/api/parent/dashboard?student_id=42&review_cursor=opaque&review_limit=5&recent_limit=4', expect.any(Object))
  })
})

describe('ApiClient parent assignment contracts', () => {
  it('serializes server-side assignment filters and cursor pagination', async () => {
    const client = new ApiClient('/api')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [], next_cursor: null }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    await client.parentAssignments({ studentId: 7, status: 'assigned', subject: 'Mathematics', due: 'overdue', cursor: 'opaque', limit: 8 })
    expect(fetchMock).toHaveBeenCalledWith('/api/parent/assignments?student_id=7&status=assigned&subject=Mathematics&due=overdue&cursor=opaque&limit=8', expect.any(Object))
  })

  it('sends the exact version and stable request id for assignment actions', async () => {
    const client = new ApiClient('/api')
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(new Response(JSON.stringify({ id: 12 }), { status: 200, headers: { 'Content-Type': 'application/json' } })))
    vi.stubGlobal('fetch', fetchMock)
    await client.publishParentAssignment(12, 'publish_1234567890abcdef', 4)
    await client.cancelParentAssignment(12, 'cancel_1234567890abcdef', 5, 'Schedule changed')
    expect(fetchMock).toHaveBeenNthCalledWith(1, '/api/parent/assignments/12/publish', expect.objectContaining({ method: 'POST', body: JSON.stringify({ request_id: 'publish_1234567890abcdef', expected_version: 4 }) }))
    expect(fetchMock).toHaveBeenNthCalledWith(2, '/api/parent/assignments/12/cancel', expect.objectContaining({ method: 'POST', body: JSON.stringify({ request_id: 'cancel_1234567890abcdef', expected_version: 5, reason: 'Schedule changed' }) }))
  })
})

describe('ApiClient learner assignment contracts', () => {
  it('uses token-derived filters and never sends a learner identifier', async () => {
    const client = new ApiClient('/api')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [], next_cursor: null }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    await client.learnerAssignments({ status: 'started', subject: 'Mathematics', due: 'overdue', cursor: 'opaque', limit: 8 })
    expect(fetchMock).toHaveBeenCalledWith('/api/learner/assignments?status=started&subject=Mathematics&due=overdue&cursor=opaque&limit=8', expect.any(Object))
    expect(fetchMock.mock.calls[0][0]).not.toContain('student_id')
  })

  it('sends only the stable request id when starting an assignment', async () => {
    const client = new ApiClient('/api')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({}), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    await client.startLearnerAssignment(12, 'start_1234567890abcdef')
    expect(fetchMock).toHaveBeenCalledWith('/api/learner/assignments/12/start', expect.objectContaining({ method: 'POST', body: JSON.stringify({ request_id: 'start_1234567890abcdef' }) }))
  })
})

describe('ApiClient learning library contract', () => {
  it('uses token-derived filters and forwards cursor pagination without a learner id', async () => {
    const client = new ApiClient('/api')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [], next_cursor: null }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    await client.learningLibrary({ subject: 'Mathematics', topic: 'fractions', status: 'ready', order: 'oldest', cursor: 'opaque', limit: 8 })
    expect(fetchMock).toHaveBeenCalledWith('/api/revision/learner/lessons?subject=Mathematics&topic=fractions&status=ready&order=oldest&cursor=opaque&limit=8', expect.any(Object))
    expect(fetchMock.mock.calls[0][0]).not.toContain('student_id')
  })
})

describe('ApiClient Bible Learning contracts', () => {
  it('uses learner-owned endpoints, exact identifiers and cursor filters', async () => {
    const client = new ApiClient('/api')
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(new Response(JSON.stringify({ items: [], next_cursor: null }), { status: 200, headers: { 'Content-Type': 'application/json' } })))
    vi.stubGlobal('fetch', fetchMock)
    await client.bibleLearningOptions()
    await client.generateBibleLearningLesson({
      request_id: 'bible_1234567890abcdef', category_id: 'bible-stories', topic_id: 'david-and-goliath',
      difficulty: 'Medium', question_count: 5,
    })
    await client.bibleLearningLibrary({ categoryId: 'bible-stories', topicId: 'david-and-goliath', status: 'ready', cursor: '12', limit: 8 })
    expect(fetchMock).toHaveBeenNthCalledWith(1, '/api/bible-learning/learner/options', expect.any(Object))
    expect(fetchMock).toHaveBeenNthCalledWith(2, '/api/bible-learning/learner/lessons', expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ request_id: 'bible_1234567890abcdef', category_id: 'bible-stories', topic_id: 'david-and-goliath', difficulty: 'Medium', question_count: 5 }),
    }))
    expect(fetchMock).toHaveBeenNthCalledWith(3, '/api/bible-learning/learner/lessons?category_id=bible-stories&topic_id=david-and-goliath&status=ready&cursor=12&limit=8', expect.any(Object))
    expect(fetchMock.mock.calls[2][0]).not.toContain('student_id')
  })
})
