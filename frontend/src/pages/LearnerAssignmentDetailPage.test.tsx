import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import type { LearnerAssignmentDetail } from '../api/types'
import LearnerAssignmentDetailPage from './LearnerAssignmentDetailPage'

const api = vi.hoisted(() => ({ learnerAssignment: vi.fn(), startLearnerAssignment: vi.fn() }))
vi.mock('../api/client', async (loadOriginal) => ({ ...(await loadOriginal<typeof import('../api/client')>()), apiClient: api }))

const assignment: LearnerAssignmentDetail = {
  id: 12, title: 'Fractions assignment', grade: 5, term: 1, subject: 'Mathematics', strand: 'Fractions',
  difficulty: 'Medium', question_count: 5, status: 'assigned', due_at: null, is_overdue: false,
  is_late_submission: false, has_started: false, has_submitted: false, feedback_available: false,
  assessment_id: 30, assessment_status: 'ready', next_action: 'start', published_at: '2026-11-20T09:00:00Z',
  started_at: null, submitted_at: null, completed_at: null, updated_at: '2026-11-20T09:00:00Z',
  instructions: 'Show your working.', allowed_actions: ['start'],
}

function view() {
  return render(<MemoryRouter initialEntries={['/learner/assignments/12']}><Routes><Route path="/learner/assignments/:assignmentId" element={<LearnerAssignmentDetailPage />} /><Route path="/learner/practice/:assessmentId" element={<h1>Practice opened</h1>} /></Routes></MemoryRouter>)
}

describe('LearnerAssignmentDetailPage', () => {
  afterEach(cleanup)
  beforeEach(() => {
    api.learnerAssignment.mockReset().mockResolvedValue(assignment)
    api.startLearnerAssignment.mockReset()
    vi.stubGlobal('crypto', { randomUUID: vi.fn().mockReturnValue('11111111-2222-3333-4444-555555555555') })
  })

  it('keeps one start request id across an uncertain retry and uses the returned path', async () => {
    api.startLearnerAssignment.mockRejectedValueOnce(new ApiError('Unavailable', 503)).mockResolvedValueOnce({ assignment: { ...assignment, status: 'started', next_action: 'continue', allowed_actions: ['continue'] }, assessment_id: 30, practice_path: '/learner/practice/30' })
    view()
    fireEvent.click(await screen.findByRole('button', { name: 'Start Assignment' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/temporarily unavailable/i)
    fireEvent.click(screen.getByRole('button', { name: 'Start Assignment' }))
    expect(await screen.findByRole('heading', { name: 'Practice opened' })).toBeVisible()
    expect(api.startLearnerAssignment).toHaveBeenNthCalledWith(1, 12, 'start_11111111222233334444555555555555')
    expect(api.startLearnerAssignment).toHaveBeenNthCalledWith(2, 12, 'start_11111111222233334444555555555555')
  })

  it('renders safe unavailable detail without leaking backend text', async () => {
    api.learnerAssignment.mockRejectedValue(new ApiError('Other learner private title', 404))
    view()
    expect(await screen.findByRole('heading', { name: 'Assignment unavailable' })).toBeVisible()
    expect(screen.getByRole('alert')).not.toHaveTextContent('private title')
  })

  it('opens completed feedback without calling start', async () => {
    api.learnerAssignment.mockResolvedValue({ ...assignment, status: 'completed', next_action: 'view_feedback', feedback_available: true, allowed_actions: ['view_feedback'] })
    view()
    fireEvent.click(await screen.findByRole('button', { name: 'View Feedback' }))
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Practice opened' })).toBeVisible())
    expect(api.startLearnerAssignment).not.toHaveBeenCalled()
  })
})
