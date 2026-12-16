import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiClient } from '../api/client'
import ProfilePage from './ProfilePage'

const logoutLearner = vi.fn()
vi.mock('../auth/AuthContext', () => ({ useAuth: () => ({ user: { role: 'learner', full_name: 'Fallback Learner' }, logoutLearner }) }))

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  logoutLearner.mockReset()
})

describe('ProfilePage', () => {
  it('shows only authoritative parent-managed learner identity and working actions', async () => {
    vi.spyOn(apiClient, 'learnerIdentity').mockResolvedValue({
      user: { id: 9, full_name: 'MVP Learner', email: null, username: 'learner', role: 'learner', parent_id: 1, student_id: 7, is_active: true, created_at: '2026-01-01T00:00:00Z' },
      learner: { id: 7, parent_id: 1, name: 'MVP Learner', grade: 5, age_group: '10–12', created_at: '2026-01-01T00:00:00Z' },
    })
    render(<MemoryRouter initialEntries={['/learner/profile']}><Routes><Route path="/learner/profile" element={<ProfilePage />} /><Route path="/learner/progress" element={<h1>Real Progress</h1>} /><Route path="/learner/sign-in" element={<h1>Learner Sign In</h1>} /></Routes></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: 'MVP Learner' })).toBeVisible()
    expect(screen.getByText('Grade 5')).toBeVisible()
    expect(screen.getByText('10–12')).toBeVisible()
    expect(screen.queryByText(/stars|streak|achievements|level 4/i)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /View My Progress/ }))
    expect(await screen.findByRole('heading', { name: 'Real Progress' })).toBeVisible()
  })

  it('logs out through the existing learner session endpoint', async () => {
    vi.spyOn(apiClient, 'learnerIdentity').mockResolvedValue({
      user: { id: 9, full_name: 'MVP Learner', email: null, username: null, role: 'learner', parent_id: 1, student_id: 7, is_active: true, created_at: '2026-01-01T00:00:00Z' },
      learner: { id: 7, parent_id: 1, name: 'MVP Learner', grade: 5, age_group: null, created_at: '2026-01-01T00:00:00Z' },
    })
    logoutLearner.mockResolvedValue(undefined)
    render(<MemoryRouter initialEntries={['/learner/profile']}><Routes><Route path="/learner/profile" element={<ProfilePage />} /><Route path="/learner/sign-in" element={<h1>Learner Sign In</h1>} /></Routes></MemoryRouter>)
    fireEvent.click(await screen.findByRole('button', { name: 'Log Out' }))
    await waitFor(() => expect(logoutLearner).toHaveBeenCalledOnce())
    expect(await screen.findByRole('heading', { name: 'Learner Sign In' })).toBeVisible()
  })
})
