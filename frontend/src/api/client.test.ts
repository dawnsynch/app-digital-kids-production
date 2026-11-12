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
