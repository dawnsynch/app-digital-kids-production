import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { LearnerAssignmentPage, LearnerAssignmentSummary } from '../api/types'
import LearnerAssignmentsPage from './LearnerAssignmentsPage'

const api = vi.hoisted(() => ({ learnerAssignments: vi.fn() }))
vi.mock('../api/client', async (loadOriginal) => ({ ...(await loadOriginal<typeof import('../api/client')>()), apiClient: api }))

const item: LearnerAssignmentSummary = {
  id: 8, title: 'Fractions practice', grade: 5, term: 1, subject: 'Mathematics', strand: 'Fractions',
  difficulty: 'Medium', question_count: 5, status: 'assigned', due_at: '2026-12-01T09:00:00Z',
  is_overdue: false, is_late_submission: false, has_started: false, has_submitted: false,
  feedback_available: false, assessment_id: 20, assessment_status: 'ready', next_action: 'start',
  published_at: '2026-11-20T09:00:00Z', started_at: null, submitted_at: null, completed_at: null,
  updated_at: '2026-11-20T09:00:00Z',
}

describe('LearnerAssignmentsPage', () => {
  afterEach(cleanup)
  beforeEach(() => api.learnerAssignments.mockReset())

  it('renders empty, filtered and de-duplicated cursor pages', async () => {
    api.learnerAssignments.mockImplementation((filters: { status?: string; cursor?: string } = {}) => {
      if (filters.cursor) return Promise.resolve({ items: [item, { ...item, id: 9, title: 'Geometry' }], next_cursor: null } satisfies LearnerAssignmentPage)
      if (filters.status === 'assigned') return Promise.resolve({ items: [item], next_cursor: 'next' } satisfies LearnerAssignmentPage)
      return Promise.resolve({ items: [], next_cursor: null } satisfies LearnerAssignmentPage)
    })
    render(<MemoryRouter><LearnerAssignmentsPage /></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: 'No assignments found' })).toBeVisible()
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'assigned' } })
    expect(await screen.findByRole('heading', { name: 'Fractions practice' })).toBeVisible()
    expect(api.learnerAssignments).toHaveBeenLastCalledWith(expect.objectContaining({ status: 'assigned', limit: 8 }))
    fireEvent.click(screen.getByRole('button', { name: 'Load More Assignments' }))
    expect(await screen.findByRole('heading', { name: 'Geometry' })).toBeVisible()
    expect(screen.getAllByRole('heading', { name: 'Fractions practice' })).toHaveLength(1)
  })

  it('prevents a stale filter response from replacing current results', async () => {
    let resolveFirst!: (page: LearnerAssignmentPage) => void
    const first = new Promise<LearnerAssignmentPage>((resolve) => { resolveFirst = resolve })
    api.learnerAssignments.mockImplementation((filters: { subject?: string } = {}) => filters.subject === 'Math'
      ? Promise.resolve({ items: [{ ...item, title: 'Current result' }], next_cursor: null })
      : first)
    render(<MemoryRouter><LearnerAssignmentsPage /></MemoryRouter>)
    fireEvent.change(screen.getByLabelText('Subject'), { target: { value: 'Math' } })
    expect(await screen.findByRole('heading', { name: 'Current result' })).toBeVisible()
    resolveFirst({ items: [{ ...item, title: 'Stale result' }], next_cursor: null })
    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Stale result' })).not.toBeInTheDocument())
  })
})
