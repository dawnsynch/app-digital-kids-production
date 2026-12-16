import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import type { LearnerPracticeOptions, LearningLibraryItem, LearningLibraryPage as LearningLibraryPageDto } from '../api/types'
import LearningLibraryPage from './LearningLibraryPage'

const api = vi.hoisted(() => ({ learningLibrary: vi.fn(), learnerPracticeOptions: vi.fn() }))
vi.mock('../api/client', async (loadOriginal) => ({ ...(await loadOriginal<typeof import('../api/client')>()), apiClient: api }))

const options = {
  learner_name: 'Amina', grade: 5, terms: [1, 2, 3], difficulty: ['Easy', 'Medium', 'Hard'], question_counts: [5, 10],
  subjects: [{ id: 'mathematics', name: 'Mathematics', official_name: 'Mathematics', verification_status: 'source_verified', generation_mode: 'verified', source: { title: 'Mathematics', url: 'https://example.test', version: '2024', verification_date: '2026-11-21' }, strands: [], strand_options: [] }],
} satisfies LearnerPracticeOptions

const item: LearningLibraryItem = {
  assessment_id: 12, lesson_title: 'Learning Equivalent Fractions', subject_id: 'mathematics', subject: 'Mathematics',
  topic: 'Equivalent fractions', grade: 5, difficulty: 'Medium', generation_mode: 'general', created_at: '2026-11-21T10:00:00Z',
  assessment_status: 'ready', practice_status: 'ready', feedback_available: false,
  allowed_actions: ['open_lesson', 'resume_practice'], lesson_path: '/learner/learn/12', practice_path: '/learner/practice/12',
}

function renderPage(path = '/learner/my-learning') {
  return render(<MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/learner/my-learning" element={<LearningLibraryPage />} />
    <Route path="/learner/learn/:assessmentId" element={<h1>Stored Lesson</h1>} />
    <Route path="/learner/practice/:assessmentId" element={<h1>Existing Practice</h1>} />
    <Route path="/learner/practice" element={<h1>Generate Lesson</h1>} />
  </Routes></MemoryRouter>)
}

describe('LearningLibraryPage', () => {
  afterEach(cleanup)
  beforeEach(() => {
    api.learningLibrary.mockReset()
    api.learnerPracticeOptions.mockReset().mockResolvedValue(options)
  })

  it('renders the empty state and routes to the existing lesson generator', async () => {
    api.learningLibrary.mockResolvedValue({ items: [], next_cursor: null } satisfies LearningLibraryPageDto)
    renderPage()
    expect(await screen.findByRole('heading', { name: 'Your learning library is ready' })).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: 'Generate First Lesson' }))
    expect(await screen.findByRole('heading', { name: 'Generate Lesson' })).toBeVisible()
  })

  it('filters, paginates without duplicates, and opens stored content or the same Practice assessment', async () => {
    api.learningLibrary.mockImplementation((filters: { status?: string; cursor?: string }) => {
      if (filters.cursor) return Promise.resolve({ items: [item, { ...item, assessment_id: 13, lesson_title: 'Decimal Fractions', lesson_path: '/learner/learn/13', practice_path: '/learner/practice/13' }], next_cursor: null })
      if (filters.status === 'ready') return Promise.resolve({ items: [item], next_cursor: 'next' })
      return Promise.resolve({ items: [], next_cursor: null })
    })
    renderPage()
    fireEvent.change(await screen.findByLabelText('Status'), { target: { value: 'ready' } })
    expect(await screen.findByRole('heading', { name: 'Learning Equivalent Fractions' })).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: 'Load More Lessons' }))
    expect(await screen.findByRole('heading', { name: 'Decimal Fractions' })).toBeVisible()
    expect(screen.getAllByRole('heading', { name: 'Learning Equivalent Fractions' })).toHaveLength(1)
    fireEvent.click(screen.getAllByRole('button', { name: 'Open Lesson' })[0])
    expect(await screen.findByRole('heading', { name: 'Stored Lesson' })).toBeVisible()
  })

  it('resumes the existing assessment instead of creating another one', async () => {
    api.learningLibrary.mockResolvedValue({ items: [item], next_cursor: null } satisfies LearningLibraryPageDto)
    renderPage()
    expect(await screen.findByRole('heading', { name: 'Learning Equivalent Fractions' })).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: 'Continue Practice' }))
    expect(await screen.findByRole('heading', { name: 'Existing Practice' })).toBeVisible()
  })

  it('ignores stale responses and renders a distinct session error', async () => {
    let resolveFirst!: (page: LearningLibraryPageDto) => void
    const first = new Promise<LearningLibraryPageDto>((resolve) => { resolveFirst = resolve })
    api.learningLibrary.mockImplementation((filters: { topic?: string }) => filters.topic === 'Fractions'
      ? Promise.resolve({ items: [item], next_cursor: null })
      : first)
    renderPage()
    fireEvent.change(screen.getByLabelText('Topic'), { target: { value: 'Fractions' } })
    expect(await screen.findByRole('heading', { name: 'Learning Equivalent Fractions' })).toBeVisible()
    resolveFirst({ items: [{ ...item, lesson_title: 'Stale Lesson' }], next_cursor: null })
    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Stale Lesson' })).not.toBeInTheDocument())

    cleanup()
    api.learningLibrary.mockReset().mockRejectedValue(new ApiError('expired', 401))
    renderPage()
    expect(await screen.findByRole('alert')).toHaveTextContent('session has expired')
  })
})
