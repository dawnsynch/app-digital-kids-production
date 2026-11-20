import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AssignmentPage, Student } from '../api/types'
import ParentAssignmentsPage from './ParentAssignmentsPage'

const api = vi.hoisted(() => ({ listStudents: vi.fn(), parentAssignments: vi.fn() }))
vi.mock('../api/client', async (loadOriginal) => {
  const original = await loadOriginal<typeof import('../api/client')>()
  return { ...original, apiClient: api }
})
vi.mock('../auth/AuthContext', () => ({ useAuth: () => ({ user: { full_name: 'Parent One' }, logout: vi.fn() }) }))

const learners: Student[] = [{ id: 4, parent_id: 1, name: 'Amina', grade: 5, age_group: null, created_at: '2026-01-01T00:00:00Z' }]
const item = { id: 9, student_id: 4, learner_name: 'Amina', title: 'Fractions', grade: 5 as const, term: 1 as const, subject: 'Mathematics', strand: 'Fractions', difficulty: 'Medium' as const, question_count: 5, status: 'draft' as const, due_at: null, is_overdue: false, is_late_submission: false, assessment_id: null, assessment_status: null, version: 1, published_at: null, started_at: null, submitted_at: null, completed_at: null, cancelled_at: null, created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z' }

describe('ParentAssignmentsPage', () => {
  afterEach(cleanup)
  beforeEach(() => { api.listStudents.mockReset().mockResolvedValue(learners); api.parentAssignments.mockReset() })

  it('renders empty, filtered and cursor-paginated server states', async () => {
    api.parentAssignments.mockImplementation((filters: { studentId?: number; cursor?: string }) => {
      if (filters.cursor) return Promise.resolve({ items: [{ ...item, id: 10, title: 'Geometry' }], next_cursor: null } satisfies AssignmentPage)
      if (filters.studentId === 4) return Promise.resolve({ items: [item], next_cursor: 'cursor-2' } satisfies AssignmentPage)
      return Promise.resolve({ items: [], next_cursor: null } satisfies AssignmentPage)
    })
    render(<MemoryRouter><ParentAssignmentsPage /></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: 'No assignments found' })).toBeVisible()
    fireEvent.change(screen.getByLabelText(/^Learner/), { target: { value: '4' } })
    expect(await screen.findByRole('heading', { name: 'Fractions' })).toBeVisible()
    expect(api.parentAssignments).toHaveBeenLastCalledWith(expect.objectContaining({ studentId: 4, limit: 8 }))
    fireEvent.click(screen.getByRole('button', { name: 'Load More Assignments' }))
    expect(await screen.findByRole('heading', { name: 'Geometry' })).toBeVisible()
    expect(api.parentAssignments).toHaveBeenLastCalledWith(expect.objectContaining({ cursor: 'cursor-2' }))
  })

  it('prevents a slower stale filter response from replacing the current result', async () => {
    let resolveFirst!: (page: AssignmentPage) => void
    const first = new Promise<AssignmentPage>((resolve) => { resolveFirst = resolve })
    api.parentAssignments.mockImplementation((filters: { status?: string }) => filters.status === 'draft'
      ? Promise.resolve({ items: [{ ...item, title: 'Current' }], next_cursor: null })
      : first)
    render(<MemoryRouter><ParentAssignmentsPage /></MemoryRouter>)
    fireEvent.change(await screen.findByLabelText(/^Status/), { target: { value: 'draft' } })
    expect(await screen.findByRole('heading', { name: 'Current' })).toBeVisible()
    resolveFirst({ items: [{ ...item, title: 'Stale' }], next_cursor: null })
    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Stale' })).not.toBeInTheDocument())
  })
})
