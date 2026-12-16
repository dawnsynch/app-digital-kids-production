import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { BibleLearningLesson, LearnerPracticeAssessment } from '../api/types'
import BibleLessonPage from './BibleLessonPage'

const api = vi.hoisted(() => ({ bibleLearningLesson: vi.fn(), learnerPracticeAssessment: vi.fn() }))
vi.mock('../api/client', async (loadOriginal) => ({ ...(await loadOriginal<typeof import('../api/client')>()), apiClient: api }))

const lesson: BibleLearningLesson = {
  assessment_id: 12, catalog_version: 'phase4c1-curated-v1', category_id: 'bible-stories', category: 'Bible Stories',
  topic_id: 'david-and-goliath', topic: 'David and Goliath', grade: 5, difficulty: 'Medium',
  lesson_title: 'Learning from David and Goliath', objectives: ['Retell the main events.'],
  scripture_references: ['1 Samuel 17:1-58'], scripture_summary: 'This is a child-friendly paraphrase of the main events.',
  scripture_text_policy: 'references_and_paraphrases_only', story_or_explanation: 'David acted with courage and trusted God.',
  spiritual_lessons: ['Courage can be joined with wise action.'], practical_examples: ['Ask for help when a task feels difficult.'],
  reflection_questions: ['What encourages you in this story?'],
  questions: [{ id: 1, question: 'Who showed courage?', marks: 1, skill_tested: 'Comprehension', question_type: 'text' }],
  quiz_path: '/learner/practice/12',
}
const assessment: LearnerPracticeAssessment = {
  assessment_id: 12, grade: 5, term: 1, subject: 'Bible Learning', strand: 'David and Goliath', difficulty: 'Medium',
  status: 'ready', questions: lesson.questions, answers: null, submitted_at: null,
}

describe('BibleLessonPage', () => {
  afterEach(cleanup)

  it('separates references, paraphrase and unscored reflection before opening existing Practice', async () => {
    api.bibleLearningLesson.mockResolvedValue(lesson)
    api.learnerPracticeAssessment.mockResolvedValue(assessment)
    render(<MemoryRouter initialEntries={['/learner/bible/12']}><Routes><Route path="/learner/bible/:assessmentId" element={<BibleLessonPage />} /><Route path="/learner/practice/:assessmentId" element={<h1>Existing Practice Player</h1>} /></Routes></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: 'Learning from David and Goliath' })).toBeVisible()
    expect(screen.getByText('1 Samuel 17:1-58')).toBeVisible()
    expect(screen.getByText(/AI-generated paraphrase and explanation/i)).toBeVisible()
    expect(screen.getByText(/reflections are not submitted or marked/i)).toBeVisible()
    expect(screen.queryByText(/expected_answer|marking_guide/i)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Start Bible Quiz' }))
    expect(await screen.findByRole('heading', { name: 'Existing Practice Player' })).toBeVisible()
  })
})
