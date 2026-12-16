import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiClient, ApiError } from '../api/client'
import type { ParentSession } from '../api/types'
import { useAuth } from '../auth/AuthContext'

const formatDate = (value: string) => new Intl.DateTimeFormat('en-KE', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Africa/Nairobi' }).format(new Date(value))

export default function ParentSecurityPage() {
  const [sessions, setSessions] = useState<ParentSession[]>([])
  const [password, setPassword] = useState('')
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const { logout } = useAuth()
  const navigate = useNavigate()

  const load = async () => {
    setLoading(true)
    try { setSessions(await apiClient.parentSessions()); setError('') }
    catch { setError('Active sessions could not be loaded.') }
    finally { setLoading(false) }
  }

  useEffect(() => { void load() }, [])

  const revoke = async (session: ParentSession) => {
    setError(''); setMessage('')
    if (!password) { setError('Enter your parent password to revoke a session.'); return }
    try {
      if (session.current) {
        await logout()
        navigate('/parent/sign-in', { replace: true, state: { signedOut: true } })
        return
      }
      await apiClient.revokeParentSession(session.session_id, password)
      setPassword(''); setMessage('The selected session was revoked.'); await load()
    } catch (reason) { setError(reason instanceof ApiError ? reason.message : 'The session could not be revoked.') }
  }

  const revokeAll = async () => {
    setError(''); setMessage('')
    if (!password) { setError('Enter your parent password to log out all devices.'); return }
    try {
      await apiClient.revokeAllParentSessions(password)
      await logout()
      navigate('/parent/sign-in', { replace: true, state: { signedOut: true } })
    } catch (reason) { setError(reason instanceof ApiError ? reason.message : 'Sessions could not be revoked.') }
  }

  const changePassword = async (event: FormEvent) => {
    event.preventDefault(); setError(''); setMessage('')
    if (newPassword.length < 10 || !/[A-Za-z]/.test(newPassword) || !/\d/.test(newPassword)) {
      setError('Use at least 10 characters including a letter and number.'); return
    }
    try {
      await apiClient.changeParentPassword(currentPassword, newPassword)
      await logout()
      navigate('/parent/sign-in', { replace: true, state: { signedOut: true } })
    } catch (reason) { setError(reason instanceof ApiError ? reason.message : 'The password could not be changed.') }
  }

  return <main className="security-privacy-page" aria-labelledby="security-title">
    <header><div><p>Parent account protection</p><h1 id="security-title">Security Settings</h1><span>Review and revoke server-tracked sessions. Tokens are never stored in this browser.</span></div><button type="button" onClick={() => navigate('/parent/dashboard')}>Dashboard</button></header>
    {message ? <div className="security-privacy-message" role="status">{message}</div> : null}
    {error ? <div className="security-privacy-error" role="alert">{error}</div> : null}

    <section className="security-privacy-card" aria-labelledby="active-sessions-title">
      <div className="security-privacy-card__heading"><div><p>Server-side revocation</p><h2 id="active-sessions-title">Active Sessions</h2></div><button type="button" onClick={() => void load()}>Refresh</button></div>
      {loading ? <p role="status">Loading sessions…</p> : sessions.length ? <div className="security-session-list">{sessions.map((session) => <article key={session.session_id}><div><strong>{session.device_label || 'Browser session'} {session.current ? <em>Current</em> : null}</strong><span>Last used {formatDate(session.last_used_at)}</span><small>Expires {formatDate(session.expires_at)}</small></div><button type="button" onClick={() => void revoke(session)}>{session.current ? 'Log Out Current Session' : 'Revoke Session'}</button></article>)}</div> : <p>No active sessions were found.</p>}
      <label>Parent password<input type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} /></label>
      <button className="security-danger-button" type="button" onClick={() => void revokeAll()}>Log Out All Devices</button>
    </section>

    <section className="security-privacy-card" aria-labelledby="change-password-title">
      <h2 id="change-password-title">Change Password</h2><p>Changing your password revokes every parent and learner session connected to this account.</p>
      <form onSubmit={changePassword}><label>Current password<input type="password" autoComplete="current-password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} /></label><label>New password<input type="password" autoComplete="new-password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} /></label><button type="submit">Change Password and Sign Out</button></form>
    </section>
  </main>
}
