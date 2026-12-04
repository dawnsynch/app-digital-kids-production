import { useState, type FormEvent } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { authenticationErrorMessage, useAuth } from '../auth/AuthContext'

export default function AdminSignInPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const { login, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const user = await login({ email: email.trim().toLowerCase(), password })
      if (user.role !== 'admin') {
        await logout()
        setError('This portal requires an authorized system administrator account.')
        return
      }
      const from = (location.state as { from?: string } | null)?.from
      navigate(from?.startsWith('/admin') ? from : '/admin', { replace: true })
    } catch (caught) {
      setError(authenticationErrorMessage(caught, 'Administrative sign-in failed.'))
    } finally {
      setBusy(false)
    }
  }
  return <main className="admin-signin"><section className="admin-signin__card">
    <div className="admin-brand-mark">DK</div><p className="admin-eyebrow">Dawnsynch operations</p>
    <h1>System Admin</h1><p>Restricted operational access. Privileged sessions are tracked and auditable.</p>
    <form onSubmit={submit}><label>Email<input type="email" required autoComplete="username" value={email} onChange={(event) => setEmail(event.target.value)} /></label>
      <label>Password<input type="password" required autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} /></label>
      {error ? <div className="admin-alert admin-alert--error" role="alert">{error}</div> : null}
      <button type="submit" disabled={busy}>{busy ? 'Verifying…' : 'Sign in securely'}</button>
    </form><small>MFA is required before production administrative access may be enabled.</small>
  </section></main>
}
