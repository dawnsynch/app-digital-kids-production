import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import type { AssignmentDetail, AssignmentOptions, Student } from '../api/types'
import ParentAssignmentFormPage from './ParentAssignmentFormPage'

const api = vi.hoisted(() => ({
  listStudents: vi.fn(), parentAssignment: vi.fn(), parentAssignmentOptions: vi.fn(),
  createParentAssignment: vi.fn(), updateParentAssignment: vi.fn(),
}))
vi.mock('../api/client', async (loadOriginal) => {
  const original = await loadOriginal<typeof import('../api/client')>()
  return { ...original, apiClient: api }
})

const learner: Student = { id: 4, parent_id: 1, name: 'Amina', grade: 5, age_group: null, created_at: '2026-01-01T00:00:00Z' }
const options: AssignmentOptions = { learner_id: 4, learner_name: 'Amina', grade: 5, terms: [1, 2, 3], subjects: [{ id: 'mathematics', name: 'Mathematics', official_name: 'Mathematics', verification_status: 'source_verified', generation_mode: 'verified_strand_legacy_generator', source: { title: 'KICD Mathematics', url: 'https://kicd.ac.ke/', version: 'Revised 2024', verification_date: '2026-11-20' }, strands: ['Fractions', 'Geometry'], strand_options: [] }], difficulties: ['Easy', 'Medium', 'Hard'], question_counts: [5, 10], display_timezone: 'Africa/Nairobi' }
const detail: AssignmentDetail = { id: 9, student_id: 4, learner_name: 'Amina', title: 'Fractions', grade: 5, term: 1, subject: 'Mathematics', strand: 'Fractions', difficulty: 'Medium', question_count: 5, status: 'assigned', due_at: null, is_overdue: false, is_late_submission: false, assessment_id: 20, assessment_status: 'ready', version: 2, published_at: '2026-01-02T00:00:00Z', started_at: null, submitted_at: null, completed_at: null, cancelled_at: null, created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-02T00:00:00Z', instructions: 'Work carefully', allowed_actions: ['edit', 'cancel'], linked_assessment: { assessment_id: 20, status: 'ready', review_path: null } }

function renderRoute(path: string) {
  return render(<MemoryRouter initialEntries={[path]}><Routes><Route path="/parent/assignments/new" element={<ParentAssignmentFormPage />} /><Route path="/parent/assignments/:assignmentId/edit" element={<ParentAssignmentFormPage />} /><Route path="/parent/assignments/:assignmentId" element={<h1>Saved assignment</h1>} /></Routes></MemoryRouter>)
}

describe('ParentAssignmentFormPage', () => {
  afterEach(cleanup)
  beforeEach(() => {
    Object.values(api).forEach((mock) => mock.mockReset())
    api.listStudents.mockResolvedValue([learner])
    api.parentAssignmentOptions.mockResolvedValue(options)
  })

  it('validates dependencies and keeps the same create request id across a network retry', async () => {
    api.createParentAssignment.mockRejectedValueOnce(new TypeError('network')).mockResolvedValueOnce({ ...detail, status: 'draft', version: 1, assessment_id: null, linked_assessment: null })
    renderRoute('/parent/assignments/new')
    await screen.findByText('Grade 5')
    fireEvent.click(screen.getByRole('button', { name: 'Save Draft' }))
    expect(await screen.findByText('Enter an assignment title.')).toBeVisible()
    fireEvent.change(screen.getByLabelText(/^Assignment title/), { target: { value: 'Fractions practice' } })
    fireEvent.change(screen.getByLabelText(/^Subject/), { target: { value: 'Mathematics' } })
    fireEvent.change(screen.getByLabelText(/^Topic \/ strand/), { target: { value: 'Fractions' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save Draft' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/could not be reached/i)
    fireEvent.click(screen.getByRole('button', { name: 'Save Draft' }))
    expect(await screen.findByRole('heading', { name: 'Saved assignment' })).toBeVisible()
    const firstId = api.createParentAssignment.mock.calls[0][0].request_id
    expect(api.createParentAssignment.mock.calls[1][0].request_id).toBe(firstId)
  })

  it('locks published CBC configuration and offers Reload Latest on conflict', async () => {
    api.parentAssignment.mockResolvedValue(detail)
    api.updateParentAssignment.mockRejectedValue(new ApiError('stale', 409))
    renderRoute('/parent/assignments/9/edit')
    expect(await screen.findByRole('heading', { name: 'Edit Assignment' })).toBeVisible()
    expect(screen.getByLabelText(/^Subject/)).toBeDisabled()
    expect(screen.getByLabelText(/^Assignment title/)).toBeEnabled()
    fireEvent.change(screen.getByLabelText(/^Assignment title/), { target: { value: 'Updated title' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save Changes' }))
    expect(await screen.findByRole('button', { name: 'Reload Latest' })).toBeVisible()
    expect(api.updateParentAssignment).toHaveBeenCalledWith(9, expect.objectContaining({ expected_version: 2, title: 'Updated title' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Save Changes' })).toBeEnabled())
  })

  it('does not resend an unchanged deadline when clarifying started-assignment instructions', async () => {
    const started = { ...detail, status: 'started' as const, due_at: '2030-01-02T09:30:00Z', started_at: '2026-01-03T00:00:00Z', allowed_actions: ['edit', 'cancel'] as const }
    api.parentAssignment.mockResolvedValue(started)
    api.updateParentAssignment.mockResolvedValue({ ...started, version: 3, instructions: 'Clarified instructions' })
    renderRoute('/parent/assignments/9/edit')
    await screen.findByRole('heading', { name: 'Edit Assignment' })
    fireEvent.change(screen.getByLabelText(/^Instructions/), { target: { value: 'Clarified instructions' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save Changes' }))
    expect(await screen.findByRole('heading', { name: 'Saved assignment' })).toBeVisible()
    expect(api.updateParentAssignment).toHaveBeenCalledWith(9, expect.not.objectContaining({ due_local: expect.anything() }))
  })
})
