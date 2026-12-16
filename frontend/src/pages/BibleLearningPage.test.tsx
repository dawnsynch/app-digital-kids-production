import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import type { BibleLearningLibraryPage, BibleLearningOptions } from '../api/types'
import BibleLearningPage from './BibleLearningPage'

const api = vi.hoisted(() => ({
  bibleLearningOptions: vi.fn(), bibleLearningLibrary: vi.fn(), generateBibleLearningLesson: vi.fn(),
}))
vi.mock('../api/client', async (loadOriginal) => ({ ...(await loadOriginal<typeof import('../api/client')>()), apiClient: api }))

const options: BibleLearningOptions = {
  learner_name: 'Amina', grade: 5, catalog_version: 'phase4c1-curated-v1',
  scripture_text_policy: 'references_and_paraphrases_only', question_counts: [5],
  categories: [
    { id: 'bible-stories', name: 'Bible Stories', description: 'Understand important Bible stories.', topics: [{ id: 'david-and-goliath', category_id: 'bible-stories', title: 'David and Goliath', scripture_references: ['1 Samuel 17:1-58'], supported_grades: [5, 6, 7], verification_status: 'technical_review_complete_human_review_pending' }] },
    { id: 'christian-values', name: 'Christian Values', description: 'Explore kindness and service.', topics: [{ id: 'fruit-of-the-spirit', category_id: 'christian-values', title: 'Fruit of the Spirit', scripture_references: ['Galatians 5:22-23'], supported_grades: [5, 6, 7], verification_status: 'technical_review_complete_human_review_pending' }] },
    { id: 'review-pending', name: 'Review Pending', description: 'Approved topics will appear after review.', topics: [] },
  ],
}

const emptyLibrary = { items: [], next_cursor: null } satisfies BibleLearningLibraryPage

function renderPage() {
  return render(<MemoryRouter initialEntries={['/learner/bible-learning']}><Routes>
    <Route path="/learner/bible-learning" element={<BibleLearningPage />} />
    <Route path="/learner/bible/:assessmentId" element={<h1>Saved Bible Lesson</h1>} />
    <Route path="/learner/practice/:assessmentId" element={<h1>Existing Bible Quiz</h1>} />
  </Routes></MemoryRouter>)
}

describe('BibleLearningPage', () => {
  afterEach(cleanup)
  beforeEach(() => {
    api.bibleLearningOptions.mockReset().mockResolvedValue(options)
    api.bibleLearningLibrary.mockReset().mockResolvedValue(emptyLibrary)
    api.generateBibleLearningLesson.mockReset()
  })

  it('renders only backend categories and generates from exact topic identifiers', async () => {
    api.generateBibleLearningLesson.mockResolvedValue({ assessment_id: 42 })
    renderPage()
    expect(await screen.findByRole('heading', { name: 'Explore Bible Learning' })).toBeVisible()
    expect(screen.getByRole('heading', { name: 'Bible Stories' })).toBeVisible()
    fireEvent.click(screen.getAllByRole('button', { name: 'View Topics' })[0])
    expect(screen.getAllByText('1 Samuel 17:1-58')[0]).toBeVisible()
    expect(screen.queryByText('14 Lessons')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Generate Lesson' }))
    await waitFor(() => expect(api.generateBibleLearningLesson).toHaveBeenCalledWith(expect.objectContaining({
      category_id: 'bible-stories', topic_id: 'david-and-goliath', difficulty: 'Medium', question_count: 5,
    })))
    expect(await screen.findByRole('heading', { name: 'Saved Bible Lesson' })).toBeVisible()
  })

  it('keeps one request id across an uncertain retry', async () => {
    api.generateBibleLearningLesson.mockRejectedValueOnce(new TypeError('network')).mockResolvedValueOnce({ assessment_id: 43 })
    renderPage()
    fireEvent.click((await screen.findAllByRole('button', { name: 'View Topics' }))[0])
    fireEvent.click(await screen.findByRole('button', { name: 'Generate Lesson' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('could not confirm')
    fireEvent.click(screen.getByRole('button', { name: 'Retry Safely' }))
    await waitFor(() => expect(api.generateBibleLearningLesson).toHaveBeenCalledTimes(2))
    expect(api.generateBibleLearningLesson.mock.calls[0][0].request_id).toBe(api.generateBibleLearningLesson.mock.calls[1][0].request_id)
    expect(await screen.findByRole('heading', { name: 'Saved Bible Lesson' })).toBeVisible()
  })

  it('replaces topics, focus, selection, and stale errors when the authoritative category changes', async () => {
    api.generateBibleLearningLesson.mockRejectedValue(new ApiError('provider unavailable', 503))
    renderPage()
    const viewButtons = await screen.findAllByRole('button', { name: 'View Topics' })
    fireEvent.click(viewButtons[0])
    const topicHeading = await screen.findByRole('heading', { name: 'Choose a curated topic' })
    const topicPanel = topicHeading.closest('section') as HTMLElement
    expect(topicHeading).toHaveFocus()
    expect(within(topicPanel).getByRole('heading', { name: 'David and Goliath' })).toBeVisible()
    expect(within(topicPanel).queryByRole('heading', { name: 'Fruit of the Spirit' })).not.toBeInTheDocument()
    fireEvent.click(within(topicPanel).getByRole('button', { name: 'Generate Lesson' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('temporarily unavailable')

    fireEvent.click(screen.getAllByRole('button', { name: 'View Topics' })[0])
    expect(within(topicPanel).getByRole('heading', { name: 'Fruit of the Spirit' })).toBeVisible()
    expect(within(topicPanel).queryByRole('heading', { name: 'David and Goliath' })).not.toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Viewing Topics' })).toHaveAttribute('aria-pressed', 'true')

    fireEvent.click(screen.getAllByRole('button', { name: 'View Topics' })[1])
    expect(screen.getByRole('heading', { name: 'No topics are available in this category' })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Generate Lesson' })).not.toBeInTheDocument()
  })

  it('uses a fresh request id for a new intentional generation after a known failure', async () => {
    api.generateBibleLearningLesson.mockRejectedValue(new ApiError('provider unavailable', 503))
    renderPage()
    fireEvent.click((await screen.findAllByRole('button', { name: 'View Topics' }))[0])
    fireEvent.click(screen.getByRole('button', { name: 'Generate Lesson' }))
    expect(await screen.findByRole('alert')).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: 'Retry Safely' }))
    await waitFor(() => expect(api.generateBibleLearningLesson).toHaveBeenCalledTimes(2))
    expect(api.generateBibleLearningLesson.mock.calls[0][0].request_id).not.toBe(api.generateBibleLearningLesson.mock.calls[1][0].request_id)
  })

  it('reopens stored history and continues the same quiz without generating', async () => {
    api.bibleLearningLibrary.mockResolvedValue({ items: [{
      assessment_id: 12, category_id: 'bible-stories', category: 'Bible Stories', topic_id: 'david-and-goliath',
      topic: 'David and Goliath', lesson_title: 'Learning from David and Goliath', scripture_references: ['1 Samuel 17:1-58'],
      created_at: '2026-11-25T10:00:00Z', assessment_status: 'ready', allowed_actions: ['open_lesson', 'resume_practice'],
      lesson_path: '/learner/bible/12', quiz_path: '/learner/practice/12',
    }], next_cursor: null })
    renderPage()
    expect((await screen.findAllByRole('heading', { name: 'Learning from David and Goliath' })).length).toBeGreaterThan(0)
    fireEvent.click(screen.getAllByRole('button', { name: 'Open Lesson' })[0])
    expect(await screen.findByRole('heading', { name: 'Saved Bible Lesson' })).toBeVisible()
    expect(api.generateBibleLearningLesson).not.toHaveBeenCalled()
  })
})
