import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, apiClient } from '../api/client'
import type { LearnerAISettings, ParentAISettings } from '../api/types'
import ParentAIControlsPage from './ParentAIControlsPage'

const effective = {
  household_daily_limit: 8, learner_daily_limit: 4, academic_lesson_daily_limit: 2,
  practice_daily_limit: 3, max_practice_questions: 5, allow_self_directed_generation: true,
  allow_bible_generation: true, household_cost_ceiling_usd: '1.00',
  global_daily_spend_ceiling_usd: '10.00', reset_at: '2026-12-05T21:00:00Z',
}

const learner: LearnerAISettings = {
  student_id: 11, learner_name: 'Amina', grade: 5, version: 3,
  daily_academic_lesson_limit: 2, daily_practice_limit: 3, max_practice_questions: 5,
  allow_self_directed_generation: true, allow_bible_generation: true, effective,
  usage: { total_used: 1, lessons_used: 1, practice_used: 0, household_used: 2,
    learner_remaining: 3, lesson_remaining: 1, practice_remaining: 3,
    household_remaining: 6, reset_at: effective.reset_at },
}

function settings(): ParentAISettings {
  return {
    household: { version: 2, daily_generation_limit: 8, daily_cost_ceiling_usd: '1.00',
      effective_daily_generation_limit: 8, effective_cost_ceiling_usd: '1.00',
      platform_daily_generation_maximum: 100, platform_daily_spend_ceiling_usd: '10.00' },
    learners: [learner],
  }
}

afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('ParentAIControlsPage', () => {
  it('shows effective and remaining allowances and saves a household boundary', async () => {
    vi.spyOn(apiClient, 'parentAISettings').mockResolvedValue(settings())
    vi.spyOn(apiClient, 'updateHouseholdAISettings').mockResolvedValue({ ...settings().household, version: 3, daily_generation_limit: 6, effective_daily_generation_limit: 6 })
    render(<MemoryRouter><ParentAIControlsPage /></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: 'AI Learning Controls' })).toBeInTheDocument()
    expect(screen.getByText('3 AI requests left today')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText(/Daily household request allowance/), { target: { value: '6' } })
    fireEvent.change(screen.getAllByLabelText('Reason for this change')[0], { target: { value: 'Family routine update' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save household controls' }))
    await waitFor(() => expect(apiClient.updateHouseholdAISettings).toHaveBeenCalledWith(expect.objectContaining({ expected_version: 2, daily_generation_limit: 6, reason: 'Family routine update' })))
    expect(await screen.findByText('Household AI allowance saved.')).toBeInTheDocument()
  })

  it('requires confirmation for learner restrictions and surfaces stale-version conflicts', async () => {
    vi.spyOn(apiClient, 'parentAISettings').mockResolvedValue(settings())
    vi.spyOn(apiClient, 'updateLearnerAISettings').mockRejectedValue(new ApiError('AI controls changed; reload before retrying', 409))
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    render(<MemoryRouter><ParentAIControlsPage /></MemoryRouter>)
    const switchInput = await screen.findByLabelText(/Allow self-directed AI generation/)
    fireEvent.click(switchInput)
    fireEvent.change(screen.getAllByLabelText('Reason for this change')[1], { target: { value: 'Focus on assigned work' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save learner controls' }))
    expect(window.confirm).toHaveBeenCalled()
    expect(await screen.findByRole('alert')).toHaveTextContent('AI controls changed; reload before retrying')
  })

  it('resets only after confirmation and uses the current learner version', async () => {
    vi.spyOn(apiClient, 'parentAISettings').mockResolvedValue(settings())
    vi.spyOn(apiClient, 'resetLearnerAISettings').mockResolvedValue({ ...learner, version: 4 })
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    render(<MemoryRouter><ParentAIControlsPage /></MemoryRouter>)
    fireEvent.click(await screen.findByRole('button', { name: 'Reset to defaults' }))
    await waitFor(() => expect(apiClient.resetLearnerAISettings).toHaveBeenCalledWith(11, 3))
    expect(await screen.findByText('Platform defaults restored.')).toBeInTheDocument()
  })
})
