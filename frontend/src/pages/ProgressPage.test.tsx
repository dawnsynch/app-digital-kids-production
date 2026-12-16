import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiClient } from '../api/client'
import ProgressPage from './ProgressPage'

const quality = { included_released_assessments: 2, excluded_unreleased: 1, excluded_invalid_marks: 0, excluded_legacy_unreconciled: 0 }
const scope = { learner_id: 1, released_from: null, released_to: null, subject: null, strand: null, grade: null, term: null }
const historyItem = {
  assessment_id: 9, grade: 5, term: 1, subject: 'Mathematics', strand: 'Fractions', score: 8,
  total_marks: 10, percentage: 80, submitted_at: '2026-01-01T08:00:00Z',
  marking_completed_at: '2026-01-01T09:00:00Z', released_at: '2026-01-01T10:00:00Z', marking_version: 1,
}

function mockProgress(empty = false) {
  vi.spyOn(apiClient, 'learnerProgressSummary').mockResolvedValue({
    scope, completed_assessments: empty ? 0 : 2, average_percentage: empty ? null : 75,
    latest_percentage: empty ? null : 80, last_released_at: empty ? null : historyItem.released_at,
    practice_areas: [], practice_areas_status: 'insufficient_data', data_quality: quality,
  })
  vi.spyOn(apiClient, 'learnerSubjectPerformance').mockResolvedValue({ scope, data_quality: quality, items: empty ? [] : [{
    subject: 'Mathematics', strand: null, average_percentage: 75, assessment_count: 2,
    latest_percentage: 80, last_released_at: historyItem.released_at, classification: 'insufficient_data',
  }] })
  vi.spyOn(apiClient, 'learnerStrandPerformance').mockResolvedValue({ scope, data_quality: quality, items: empty ? [] : [{
    subject: 'Mathematics', strand: 'Fractions', average_percentage: 75, assessment_count: 2,
    latest_percentage: 80, last_released_at: historyItem.released_at, classification: 'insufficient_data',
  }] })
  vi.spyOn(apiClient, 'learnerProgressHistory').mockResolvedValue({ items: empty ? [] : [historyItem], next_cursor: null })
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('ProgressPage', () => {
  it('renders real released-assessment values without unsupported metric claims', async () => {
    mockProgress()
    render(<ProgressPage />)
    expect(screen.getByRole('status')).toHaveTextContent('Loading released progress')
    expect((await screen.findAllByText('75%')).length).toBeGreaterThan(0)
    expect(screen.getByText('2', { selector: 'strong' })).toBeInTheDocument()
    expect(screen.getByText('Fractions')).toBeInTheDocument()
    expect(screen.queryByText(/learning time|lessons completed/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/Learning Explorer|Day Streak|Mathematics Star/i)).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Learning Milestones' })).toBeVisible()
  })

  it('renders an explainable empty state', async () => {
    mockProgress(true)
    render(<ProgressPage />)
    expect(await screen.findByText('No released results yet')).toBeInTheDocument()
    expect(screen.getByText(/only after parent review and release/i)).toBeInTheDocument()
  })

  it('reloads when the subject filter changes', async () => {
    mockProgress()
    render(<ProgressPage />)
    const subject = await screen.findByLabelText('Subject')
    fireEvent.change(subject, { target: { value: 'Mathematics' } })
    await waitFor(() => expect(apiClient.learnerProgressSummary).toHaveBeenLastCalledWith({ subject: 'Mathematics' }))
  })

  it('shows an accessible error and retry action', async () => {
    mockProgress()
    vi.mocked(apiClient.learnerProgressSummary).mockRejectedValueOnce(new Error('offline'))
    render(<ProgressPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Progress could not be loaded')
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect((await screen.findAllByText('75%')).length).toBeGreaterThan(0)
  })
})
