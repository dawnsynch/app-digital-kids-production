import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import PracticeQuestionPage from './PracticeQuestionPage'

const practice = vi.hoisted(() => ({
  assessment: {
    assessment_id: 22, student_id: 2, grade: 5, term: 1, subject: 'Mathematics', strand: 'Fractions',
    difficulty: 'Medium', status: 'ready', submitted_at: null, answers: null,
    questions: [
      { id: 1, question: 'First question?', marks: 2, skill_tested: 'Recall', question_type: 'text' },
      { id: 2, question: 'Second question?', marks: 2, skill_tested: 'Explain', question_type: 'text' },
    ],
  },
  receipt: null, feedback: null, drafts: { 1: 'First saved draft', 2: 'Second saved draft' }, loading: false, error: '',
  loadAssessment: vi.fn(), submitAssessment: vi.fn(), loadFeedback: vi.fn(), setDraft: vi.fn(),
}))

vi.mock('../practice/PracticeContext', () => ({ usePractice: () => practice }))
vi.mock('../auth/AuthContext', () => ({ useAuth: () => ({ logoutLearner: vi.fn() }) }))

function renderPage() {
  return render(<MemoryRouter initialEntries={['/learner/practice/22']}><Routes>
    <Route path="/learner/practice/:assessmentId" element={<PracticeQuestionPage />} />
  </Routes></MemoryRouter>)
}

describe('PracticeQuestionPage final submission', () => {
  afterEach(cleanup)
  beforeEach(() => {
    practice.loadAssessment.mockReset().mockResolvedValue(practice.assessment)
    practice.submitAssessment.mockReset().mockResolvedValue({})
    practice.setDraft.mockReset()
    vi.spyOn(window, 'confirm').mockReturnValue(true)
  })

  it('keeps question drafts while navigating and exposes a confirmed final action', async () => {
    renderPage()
    expect(await screen.findByDisplayValue('First saved draft')).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: /Next/ }))
    expect(screen.getByDisplayValue('Second saved draft')).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: 'Previous' }))
    expect(screen.getByDisplayValue('First saved draft')).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: /Question 2, answered/ }))
    fireEvent.click(screen.getByRole('button', { name: /Review Answers/ }))
    const submit = screen.getByRole('button', { name: /Submit Final Answers/ })
    expect(submit).toBeVisible()
    expect(submit).toHaveClass('practice-review__final-button')
    fireEvent.click(submit)
    expect(window.confirm).toHaveBeenCalledWith(expect.stringContaining('cannot be changed'))
    expect(practice.submitAssessment).toHaveBeenCalledWith(22)
  })
})
