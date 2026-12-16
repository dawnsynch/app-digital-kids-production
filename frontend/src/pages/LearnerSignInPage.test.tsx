import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiClient } from '../api/client'
import { AuthProvider } from '../auth/AuthContext'
import type { User } from '../api/types'
import LearnerSignInPage from './LearnerSignInPage'

const learner: User = {
  id: 11, full_name: 'Independent Learner', email: null, username: null,
  role: 'learner', parent_id: 10, student_id: 31, is_active: true,
  created_at: '2026-12-12T00:00:00Z',
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={['/learner/sign-in']}>
      <AuthProvider>
        <Routes>
          <Route path="/learner/sign-in" element={<LearnerSignInPage />} />
          <Route path="/learner/dashboard" element={<h1>Learner dashboard</h1>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  cleanup()
  apiClient.setAccessToken(null)
  vi.restoreAllMocks()
})

describe('LearnerSignInPage', () => {
  it('signs in with an opaque learner ID and six-digit PIN without persisting credentials', async () => {
    vi.spyOn(apiClient, 'learnerLogin').mockResolvedValue({ access_token: 'learner-token', token_type: 'bearer', user: learner })
    vi.spyOn(apiClient, 'currentUser').mockResolvedValue(learner)
    renderPage()

    fireEvent.change(screen.getByLabelText('Learner Login ID'), { target: { value: 'LK_ABCDEFGHIJKLMNOPQRSTUV' } })
    fireEvent.change(screen.getByLabelText('Six-digit PIN'), { target: { value: '246810' } })
    fireEvent.click(screen.getByRole('button', { name: /Start Learning/ }))

    expect(await screen.findByRole('heading', { name: 'Learner dashboard' })).toBeInTheDocument()
    expect(apiClient.learnerLogin).toHaveBeenCalledWith('lk_abcdefghijklmnopqrstuv', '246810')
    expect(localStorage).toHaveLength(0)
  })

  it('shows generic credential, restriction and rate-limit feedback', async () => {
    vi.spyOn(apiClient, 'learnerLogin').mockRejectedValueOnce(new ApiError('invalid', 401))
      .mockRejectedValueOnce(new ApiError('restricted', 403))
      .mockRejectedValueOnce(new ApiError('limited', 429, undefined, 30))
    renderPage()
    const id = screen.getByLabelText('Learner Login ID')
    const pin = screen.getByLabelText('Six-digit PIN')
    fireEvent.change(id, { target: { value: 'lk_abcdefghijklmnopqrstuv' } })

    fireEvent.change(pin, { target: { value: '000000' } })
    fireEvent.click(screen.getByRole('button', { name: /Start Learning/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent('login ID or PIN is incorrect')

    fireEvent.change(pin, { target: { value: '000000' } })
    fireEvent.click(screen.getByRole('button', { name: /Start Learning/ }))
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Ask a parent or guardian'))

    fireEvent.change(pin, { target: { value: '000000' } })
    fireEvent.click(screen.getByRole('button', { name: /Start Learning/ }))
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('about 30 seconds'))
  })
})
