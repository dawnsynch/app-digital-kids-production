import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import type { ParentAssessmentDetail } from '../api/types'
import ParentAssessmentDetailPage from './ParentAssessmentDetailPage'

const api = vi.hoisted(() => ({
  parentAssessment: vi.fn(), markParentAssessment: vi.fn(), reviewParentAssessment: vi.fn(), releaseParentAssessment: vi.fn(),
}))
vi.mock('../api/client', async (loadOriginal) => ({ ...(await loadOriginal<typeof import('../api/client')>()), apiClient: api }))

const submitted = {
  assessment_id: 12, student_id: 3, learner_name: 'Amina', grade: 5, term: 1,
  subject: 'Mathematics', strand: 'Fractions', difficulty: 'Medium', status: 'submitted',
  submitted_at: '2026-11-30T10:00:00Z', marking_completed_at: null, reviewed_at: null, released_at: null,
  questions: [
    { id: 1, question: 'What is one half?', expected_answer: '1/2', marking_guide: 'Accept equivalent notation.', marks: 2, skill_tested: 'Fractions' },
    { id: 2, question: 'What is one quarter?', expected_answer: '1/4', marking_guide: 'Accept equivalent notation.', marks: 2, skill_tested: 'Fractions' },
  ],
  answers: [{ question_id: 1, answer: '1/2' }, { question_id: 2, answer: '1/4' }], result: null, audit_events: [],
} as ParentAssessmentDetail

function renderPage() {
  return render(<MemoryRouter initialEntries={['/parent/assessments/12']}><Routes>
    <Route path="/parent/assessments/:assessmentId" element={<ParentAssessmentDetailPage />} />
  </Routes></MemoryRouter>)
}

describe('ParentAssessmentDetailPage', () => {
  afterEach(cleanup)
  beforeEach(() => {
    Object.values(api).forEach((mock) => mock.mockReset())
    api.parentAssessment.mockResolvedValue(submitted)
  })

  it('prevents duplicate marking clicks, announces progress and pages questions', async () => {
    let finishMarking!: (value: ParentAssessmentDetail) => void
    api.markParentAssessment.mockReturnValue(new Promise((resolve) => { finishMarking = resolve }))
    renderPage()
    expect(await screen.findByRole('heading', { name: 'Mathematics · Fractions' })).toBeVisible()
    expect(screen.getByRole('heading', { name: 'What is one half?' })).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: 'Next Question' }))
    expect(screen.getByRole('heading', { name: 'What is one quarter?' })).toBeVisible()

    const mark = screen.getByRole('button', { name: 'Start AI Marking' })
    fireEvent.click(mark)
    fireEvent.click(mark)
    expect(api.markParentAssessment).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('status')).toHaveTextContent('AI is reviewing the answers')
    expect(screen.getByRole('button', { name: /Marking with AI/ })).toBeDisabled()
    finishMarking({ ...submitted, status: 'needs_review' })
    await waitFor(() => expect(api.parentAssessment).toHaveBeenCalledTimes(2))
  })

  it('offers retry only for a retryable marking failure', async () => {
    api.markParentAssessment.mockRejectedValue(new ApiError('AI marking timed out. Your submission is saved. Please retry.', 503))
    api.parentAssessment.mockResolvedValueOnce(submitted).mockResolvedValueOnce({ ...submitted, status: 'marking_failed' })
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Start AI Marking' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('AI marking timed out')
    expect(screen.getByRole('button', { name: 'Retry AI Marking' })).toBeVisible()
  })

  it('does not offer an immediate retry for invalid provider output', async () => {
    api.markParentAssessment.mockRejectedValue(new ApiError('AI marking returned an invalid result. Your submission is saved.', 502))
    api.parentAssessment.mockResolvedValueOnce(submitted).mockResolvedValueOnce({ ...submitted, status: 'marking_failed' })
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Start AI Marking' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('invalid result')
    expect(screen.queryByRole('button', { name: 'Retry AI Marking' })).not.toBeInTheDocument()
  })
})
