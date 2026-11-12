import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiClient } from '../api/client'
import type { ParentDashboardResponse } from '../api/types'
import ParentDashboardPage from './ParentDashboardPage'

const logout = vi.fn()
vi.mock('../auth/AuthContext', () => ({ useAuth: () => ({ logout }) }))

const scope = { learner_id: 11, released_from: null, released_to: null, subject: null, strand: null, grade: null, term: null }
const quality = { included_released_assessments: 2, excluded_unreleased: 1, excluded_invalid_marks: 0, excluded_legacy_unreconciled: 0 }

function response(overrides: Partial<ParentDashboardResponse> = {}): ParentDashboardResponse {
  return {
    parent: { id: 1, full_name: 'Dashboard Parent', email: 'parent@example.com' },
    learners: [
      { id: 11, name: 'Amina', grade: 5, age_group: '10-12', created_at: '2026-01-01T00:00:00Z' },
      { id: 12, name: 'Juma', grade: 6, age_group: null, created_at: '2026-01-02T00:00:00Z' },
    ],
    selected_learner: { id: 11, name: 'Amina', grade: 5, age_group: '10-12', created_at: '2026-01-01T00:00:00Z' },
    progress: {
      scope, completed_assessments: 2, average_percentage: 75, latest_percentage: 80,
      last_released_at: '2026-02-01T10:00:00Z', practice_areas: [],
      practice_areas_status: 'insufficient_data', data_quality: quality,
    },
    recent_released: [{
      assessment_id: 5, grade: 5, term: 1, subject: 'Mathematics', strand: 'Fractions',
      score: 8, total_marks: 10, percentage: 80, submitted_at: '2026-02-01T08:00:00Z',
      marking_completed_at: '2026-02-01T09:00:00Z', released_at: '2026-02-01T10:00:00Z', marking_version: 1,
    }],
    review_counts: { submitted: 1, marking: 0, marking_failed: 1, needs_review: 2, marked: 1 },
    review_queue: { items: [{
      assessment_id: 9, student_id: 11, learner_name: 'Amina', grade: 5, term: 1,
      subject: 'English', strand: 'Writing', status: 'submitted', submitted_at: '2026-02-02T08:00:00Z',
      marking_completed_at: null, released_at: null,
    }], next_cursor: null },
    ...overrides,
  }
}

function renderPage() {
  return render(<MemoryRouter><ParentDashboardPage /></MemoryRouter>)
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  logout.mockReset()
})

describe('ParentDashboardPage', () => {
  it('renders parent identity, owned learners, released progress and supported review states', async () => {
    vi.spyOn(apiClient, 'parentDashboard').mockResolvedValue(response())
    renderPage()
    expect(await screen.findByRole('heading', { name: 'Welcome, Dashboard Parent' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Amina/ })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: /Juma/ })).toBeInTheDocument()
    expect(screen.getByText('75%')).toBeInTheDocument()
    expect(screen.getByText('Awaiting marking')).toBeInTheDocument()
    expect(screen.getByText('Ready for release')).toBeInTheDocument()
    expect(screen.getByText('Mathematics')).toBeInTheDocument()
    expect(screen.queryByText(/streak|achievement|learning duration/i)).not.toBeInTheDocument()
  })

  it('renders a meaningful no-learners state', async () => {
    vi.spyOn(apiClient, 'parentDashboard').mockResolvedValue(response({
      learners: [], selected_learner: null, progress: null, recent_released: [],
      review_counts: { submitted: 0, marking: 0, marking_failed: 0, needs_review: 0, marked: 0 },
      review_queue: { items: [], next_cursor: null },
    }))
    renderPage()
    expect(await screen.findByText('No learners yet')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Add Your First Learner' })).toBeInTheDocument()
  })

  it('shows loading and recoverable error states', async () => {
    vi.spyOn(apiClient, 'parentDashboard').mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce(response())
    renderPage()
    expect(screen.getByRole('status', { name: 'Loading parent dashboard' })).toBeInTheDocument()
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
    fireEvent.click(screen.getByRole('button', { name: 'Try Again' }))
    expect(await screen.findByRole('heading', { name: 'Welcome, Dashboard Parent' })).toBeInTheDocument()
  })

  it('clears old progress while switching learners and renders the selected response', async () => {
    let resolveSecond: (value: ParentDashboardResponse) => void = () => undefined
    vi.spyOn(apiClient, 'parentDashboard').mockImplementation((options) => {
      if (options?.studentId === 12) return new Promise((resolve) => { resolveSecond = resolve })
      return Promise.resolve(response())
    })
    renderPage()
    expect(await screen.findByText('75%')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Juma/ }))
    expect(screen.queryByText('75%')).not.toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Loading Juma dashboard')
    resolveSecond(response({
      selected_learner: { id: 12, name: 'Juma', grade: 6, age_group: null, created_at: '2026-01-02T00:00:00Z' },
      progress: { ...response().progress!, scope: { ...scope, learner_id: 12 }, average_percentage: 40, latest_percentage: 40 },
      recent_released: [], review_queue: { items: [], next_cursor: null },
    }))
    expect((await screen.findAllByText('40%')).length).toBe(2)
    expect(screen.getByRole('button', { name: /Juma/ })).toHaveAttribute('aria-pressed', 'true')
  })

  it('clears the authenticated session on logout', async () => {
    vi.spyOn(apiClient, 'parentDashboard').mockResolvedValue(response())
    renderPage()
    await screen.findByRole('heading', { name: 'Welcome, Dashboard Parent' })
    fireEvent.click(screen.getByRole('button', { name: 'Sign Out' }))
    expect(logout).toHaveBeenCalledOnce()
  })
})
