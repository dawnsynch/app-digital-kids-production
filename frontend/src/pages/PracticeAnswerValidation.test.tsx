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
  receipt: null, feedback: null, drafts: { 1: 'First saved draft', 2: '   ' }, loading: false, error: '',
  loadAssessment: vi.fn(), submitAssessment: vi.fn(), loadFeedback: vi.fn(), setDraft: vi.fn(),
}))

vi.mock('../practice/PracticeContext', () => ({ usePractice: () => practice }))
vi.mock('../auth/AuthContext', () => ({ useAuth: () => ({ logoutLearner: vi.fn() }) }))

describe('Practice answer validation', () => {
  afterEach(cleanup)
  beforeEach(() => {
    practice.loadAssessment.mockReset().mockResolvedValue(practice.assessment)
    practice.submitAssessment.mockReset().mockResolvedValue({})
  })

  it('blocks partial and whitespace-only final submissions and preserves entered answers', async () => {
    render(<MemoryRouter initialEntries={['/learner/practice/22']}><Routes><Route path="/learner/practice/:assessmentId" element={<PracticeQuestionPage />} /></Routes></MemoryRouter>)
    fireEvent.click(await screen.findByRole('button', { name: /Question 2, unanswered/ }))
    fireEvent.click(screen.getByRole('button', { name: /Review Answers/ }))
    fireEvent.click(screen.getByRole('button', { name: /Submit Final Answers/ }))
    expect(practice.submitAssessment).not.toHaveBeenCalled()
    expect(screen.getByRole('alert')).toHaveTextContent('Please answer every question before submitting')
    expect(screen.getByText(/unanswered question: 2/)).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: 'Go to Question 2' }))
    expect(screen.getByLabelText('Your draft answer')).toHaveValue('   ')
    expect(screen.getByLabelText('Your draft answer')).toHaveAttribute('aria-invalid', 'true')
    fireEvent.click(screen.getByRole('button', { name: 'Previous' }))
    expect(screen.getByLabelText('Your draft answer')).toHaveValue('First saved draft')
  })
})
