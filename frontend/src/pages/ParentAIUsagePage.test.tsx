import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiClient } from '../api/client'
import type { ParentAIUsage } from '../api/types'
import ParentAIUsagePage from './ParentAIUsagePage'

const usage: ParentAIUsage = {
  period: 'today', period_start: '2026-12-04T00:00:00Z', requests: 2, requests_today: 2,
  estimated_cost_usd: null, cost_complete: false, quota_denials_today: 1,
  by_learner: [{ student_id: 11, learner_name: 'Amina', requests: 2, estimated_cost_usd: null, cost_complete: false }],
  by_operation: [{ operation_type: 'practice_question_generation', requests: 2, estimated_cost_usd: null, cost_complete: false }],
  recent: [{ id: 1, operation_type: 'practice_question_generation', learner_reference: 11,
    provider_status: 'success', input_tokens: null, output_tokens: null, cached_input_tokens: null,
    estimated_cost_usd: null, cost_available: false, created_at: '2026-12-04T08:00:00Z' }],
  next_cursor: null,
}

afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('ParentAIUsagePage', () => {
  it('keeps unknown provider cost distinct from zero', async () => {
    vi.spyOn(apiClient, 'parentAIUsage').mockResolvedValue(usage)
    render(<MemoryRouter><ParentAIUsagePage /></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: 'Household AI Usage' })).toBeInTheDocument()
    expect(screen.getAllByText('Unavailable').length).toBeGreaterThan(0)
    expect(screen.getByText(/Missing cost is never shown as zero/)).toBeInTheDocument()
    expect(screen.getByText('Amina')).toBeInTheDocument()
    expect(screen.getAllByText('Practice')).toHaveLength(2)
  })

  it('reloads authoritative usage when the period changes', async () => {
    vi.spyOn(apiClient, 'parentAIUsage').mockImplementation(async (period = 'today') => ({ ...usage, period }))
    render(<MemoryRouter><ParentAIUsagePage /></MemoryRouter>)
    await screen.findByRole('heading', { name: 'Household AI Usage' })
    fireEvent.change(screen.getByLabelText('Time period'), { target: { value: '7d' } })
    await waitFor(() => expect(apiClient.parentAIUsage).toHaveBeenLastCalledWith('7d'))
  })
})
