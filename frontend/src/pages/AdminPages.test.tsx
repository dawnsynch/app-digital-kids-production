import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiClient } from '../api/client'
import { AdminDashboardPage, AdminParentsPage, AdminSettingsPage } from './AdminPages'

afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('System Admin portal', () => {
  it('renders authoritative dashboard values and unavailable costs', async () => {
    vi.spyOn(apiClient, 'adminDashboard').mockResolvedValue({
      period: '7d', period_start: '2026-12-01T00:00:00Z', parents_total: 8, parents_active: 7,
      parents_suspended: 1, learners_total: 12, learners_active: 10, learners_restricted: 2,
      ai_requests: 4, ai_successful: 3, ai_failed: 1, estimated_cost: null, cost_currency: null,
      ai_usage_complete: false, effective_live_ai_enabled: false, recent_security_events: 6,
    })
    render(<AdminDashboardPage />)
    expect(await screen.findByText('Operational overview')).toBeInTheDocument()
    expect(screen.getByText('Unavailable')).toBeInTheDocument()
    expect(screen.getByText('Disabled by effective controls')).toBeInTheDocument()
  })

  it('confirms parent suspension with a mandatory reason and refreshes the directory', async () => {
    const parent = { id: 9, full_name: 'Managed Parent', email: 'managed@example.test', is_active: true, suspended_at: null, suspension_reason: null, status_version: 1, learner_count: 2, consented_learner_count: 1, created_at: '2026-12-01T00:00:00Z' }
    vi.spyOn(apiClient, 'adminParents').mockResolvedValue({ items: [parent], next_cursor: null })
    vi.spyOn(apiClient, 'changeAdminParentStatus').mockResolvedValue({ ...parent, is_active: false, status_version: 2 })
    vi.spyOn(window, 'prompt').mockReturnValue('Authorized safety review')
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    render(<AdminParentsPage />)
    fireEvent.click(await screen.findByRole('button', { name: 'Suspend' }))
    await waitFor(() => expect(apiClient.changeAdminParentStatus).toHaveBeenCalledWith(9, 'suspend', 1, 'Authorized safety review'))
    expect(apiClient.adminParents).toHaveBeenCalledTimes(2)
  })

  it('shows an optimistic concurrency conflict when settings became stale', async () => {
    vi.spyOn(apiClient, 'adminSettings').mockResolvedValue({
      version: 3, deployment_live_ai_enabled: false, runtime_live_ai_enabled: false,
      effective_live_ai_enabled: false, allowed_openai_models: ['gpt-4.1-mini'],
      deployment_allowed_openai_models: ['gpt-4.1-mini'], max_ai_requests_per_learner_per_day: 10,
      max_ai_requests_per_household_per_day: 100, max_questions_per_request: 5,
      max_marking_requests_per_hour: 20, max_daily_provider_spend_usd: null,
      academic_ai_enabled: true, bible_ai_enabled: true, learner_practice_enabled: true,
      parent_assignment_generation_enabled: true, ai_marking_enabled: true,
      pricing_version: 'unconfigured', pricing_currency: 'USD', input_cost_per_million: null,
      cached_input_cost_per_million: null, output_cost_per_million: null, updated_at: '2026-12-01T00:00:00Z',
    })
    vi.spyOn(apiClient, 'updateAdminSettings').mockRejectedValue(new ApiError('Settings changed; reload before retrying', 409))
    render(<AdminSettingsPage />)
    fireEvent.change(await screen.findByLabelText('Mandatory change reason'), { target: { value: 'Approved quota reduction' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save version 4' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Settings changed; reload before retrying')
  })
})
