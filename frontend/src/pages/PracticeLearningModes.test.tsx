import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { LearnerPracticeOptions } from '../api/types'
import PracticePage from './PracticePage'

const api = vi.hoisted(() => ({ learnerAssessments: vi.fn(), generateLearningLesson: vi.fn() }))
vi.mock('../api/client', async (loadOriginal) => {
  const original = await loadOriginal<typeof import('../api/client')>()
  return { ...original, apiClient: api }
})
vi.mock('../auth/AuthContext', () => ({ useAuth: () => ({ user: { role: 'learner' } }) }))
vi.mock('../components/ui/UIContext', () => ({ useUI: () => ({ notify: vi.fn() }) }))

const options: LearnerPracticeOptions = {
  learner_name: 'Amina', grade: 5, terms: [1, 2, 3], difficulty: ['Easy', 'Medium', 'Hard'], question_counts: [5, 10],
  subjects: [{
    id: 'mathematics', name: 'Mathematics', official_name: 'Mathematics', verification_status: 'source_verified', generation_mode: 'verified_strand_legacy_generator',
    source: { title: 'KICD Mathematics', url: 'https://kicd.ac.ke/', version: '2024', verification_date: '2026-11-20' },
    strands: ['Numbers'], strand_options: [{ id: 'math-g5-numbers', name: 'Numbers', verification_status: 'source_verified', source: { title: 'KICD Mathematics', url: 'https://kicd.ac.ke/', version: '2024', verification_date: '2026-11-20' }, sub_strands: [{ id: 'math-g5-numbers-fractions', name: 'Fractions', verification_status: 'source_verified', objectives: [] }] }],
  }],
}

vi.mock('../practice/PracticeContext', () => ({
  usePractice: () => ({ options, loading: false, error: '', loadOptions: vi.fn(), generate: vi.fn() }),
}))

function renderPage() {
  return render(<MemoryRouter initialEntries={['/learner/practice']}><Routes><Route path="/learner/practice" element={<PracticePage />} /><Route path="/learner/learn/:assessmentId" element={<h1>Generated Lesson</h1>} /></Routes></MemoryRouter>)
}

describe('Practice lesson generation', () => {
  beforeEach(() => {
    api.learnerAssessments.mockReset().mockResolvedValue([])
    api.generateLearningLesson.mockReset().mockResolvedValue({ assessment_id: 42 })
  })
  afterEach(cleanup)

  it('hides technical generation modes and uses the approved lesson pathway', async () => {
    renderPage()
    expect(screen.queryByText('Choose how this lesson should be prepared')).not.toBeInTheDocument()
    expect(screen.queryByRole('radio', { name: /General AI Learning|CBC-Aligned Learning/ })).not.toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Educational topic'), { target: { value: 'Equivalent fractions' } })
    fireEvent.click(screen.getByRole('button', { name: /Learn This Topic/ }))
    await waitFor(() => expect(api.generateLearningLesson).toHaveBeenCalledWith(expect.objectContaining({ generation_mode: 'general', subject_id: 'mathematics', topic: 'Equivalent fractions' })))
    expect(await screen.findByRole('heading', { name: 'Generated Lesson' })).toBeVisible()
  })

})
