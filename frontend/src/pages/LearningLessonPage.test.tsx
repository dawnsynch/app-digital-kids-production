import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import type { LearningLesson } from '../api/types'
import LearningLessonPage from './LearningLessonPage'

const api = vi.hoisted(() => ({ learningLesson: vi.fn() }))
vi.mock('../api/client', async (loadOriginal) => {
  const original = await loadOriginal<typeof import('../api/client')>()
  return { ...original, apiClient: api }
})

const lesson: LearningLesson = {
  assessment_id: 12, generation_mode: 'general', grade: 5, term: 1, subject_id: 'mathematics',
  subject: 'Mathematics', topic: 'Equivalent fractions', difficulty: 'Medium', lesson_title: 'Learning Equivalent Fractions',
  objectives: ['Explain equivalent fractions'], explanation: 'Equivalent fractions have the same value even when their numbers look different.',
  key_concepts: ['Same value', 'Multiply numerator and denominator'],
  worked_examples: [{ title: 'One half', problem: 'Show a fraction equal to 1/2.', steps: ['Multiply both parts by 2.'], solution: '2/4 equals 1/2.' }],
  curriculum_provenance: null, questions: [{ id: 1, question: 'Give a fraction equal to 1/2.', marks: 1, skill_tested: 'Fractions', question_type: 'text' }],
  practice_path: '/learner/practice/12',
}

function renderPage() {
  return render(<MemoryRouter initialEntries={['/learner/learn/12']}><Routes><Route path="/learner/learn/:assessmentId" element={<LearningLessonPage />} /><Route path="/learner/practice/:assessmentId" element={<h1>Secure Practice Player</h1>} /></Routes></MemoryRouter>)
}

describe('LearningLessonPage', () => {
  afterEach(cleanup)

  it('renders safe lesson content and transitions to the existing Practice player', async () => {
    api.learningLesson.mockReset().mockResolvedValue(lesson)
    renderPage()
    expect(screen.getByRole('status')).toHaveTextContent('Preparing your learning page')
    expect(await screen.findByRole('heading', { name: 'Learning Equivalent Fractions' })).toBeVisible()
    expect(screen.getByText('General AI Learning')).toBeVisible()
    expect(screen.getByText(/not presented as officially KICD-approved/i)).toBeVisible()
    expect(screen.queryByText(/expected_answer/i)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Start Practice' }))
    expect(await screen.findByRole('heading', { name: 'Secure Practice Player' })).toBeVisible()
  })

  it('shows a safe session-expiry error and supports retry', async () => {
    api.learningLesson.mockReset().mockRejectedValueOnce(new ApiError('expired', 401)).mockResolvedValueOnce(lesson)
    renderPage()
    expect(await screen.findByRole('alert')).toHaveTextContent('session has expired')
    fireEvent.click(screen.getByRole('button', { name: 'Try Again' }))
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Learning Equivalent Fractions' })).toBeVisible())
  })
})
