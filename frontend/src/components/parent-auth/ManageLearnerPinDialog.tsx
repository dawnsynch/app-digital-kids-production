import { useEffect, useState, type FormEvent } from 'react'
import { ApiError, apiClient } from '../../api/client'
import type { LearnerAccessStatus, Student } from '../../api/types'
import Modal from '../learner/Modal'
import AuthFeedback from './AuthFeedback'

type Props = {
  learner: Student
  onClose: () => void
  onSaved: (message: string) => void
}

export default function ManageLearnerPinDialog({ learner, onClose, onSaved }: Props) {
  const [parentPassword, setParentPassword] = useState('')
  const [pin, setPin] = useState('')
  const [confirmPin, setConfirmPin] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [status, setStatus] = useState<LearnerAccessStatus | null>(null)
  const [loadingStatus, setLoadingStatus] = useState(true)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    let active = true
    apiClient.learnerAccessStatus(learner.id)
      .then((value) => { if (active) setStatus(value) })
      .catch(() => { if (active) setError('Learner access details could not be loaded.') })
      .finally(() => { if (active) setLoadingStatus(false) })
    return () => { active = false }
  }, [learner.id])

  const requireParentPassword = () => {
    if (parentPassword) return true
    setError('Enter your parent password to manage learner access.')
    return false
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setMessage('')
    if (!/^\d{6}$/.test(pin)) {
      setError('Enter a six-digit numeric PIN.')
      return
    }
    if (pin !== confirmPin) {
      setError('The PIN confirmation does not match.')
      return
    }
    setSubmitting(true)
    try {
      await apiClient.configureLearnerPin(learner.id, parentPassword, pin)
      onSaved(`${learner.name}'s learner PIN is ready. Previous learner sessions were signed out.`)
      onClose()
    } catch (requestError) {
      setError(requestError instanceof ApiError && requestError.status === 403
        ? 'Parent password verification failed.'
        : 'Learner access could not be updated. Try again.')
    } finally {
      setSubmitting(false)
    }
  }

  const disable = async () => {
    setError('')
    setMessage('')
    if (!requireParentPassword()) return
    setSubmitting(true)
    try {
      await apiClient.disableLearnerPin(learner.id, parentPassword)
      onSaved(`${learner.name}'s learner access was disabled and active learner sessions were revoked.`)
      onClose()
    } catch (requestError) {
      setError(requestError instanceof ApiError && requestError.status === 403
        ? 'Parent password verification failed.'
        : 'Learner access could not be disabled.')
    } finally {
      setSubmitting(false)
    }
  }

  const rotateLoginId = async () => {
    setError('')
    setMessage('')
    if (!requireParentPassword()) return
    setSubmitting(true)
    try {
      const next = await apiClient.rotateLearnerLoginId(learner.id, parentPassword)
      setStatus(next)
      setMessage('A new login ID was created. Previous login IDs and active learner sessions no longer work.')
      onSaved(`${learner.name}'s learner login ID was rotated securely.`)
    } catch (requestError) {
      setError(requestError instanceof ApiError && requestError.status === 403
        ? 'Parent password verification failed.'
        : 'The learner login ID could not be rotated.')
    } finally {
      setSubmitting(false)
    }
  }

  const toggleIndependentLogin = async () => {
    setError('')
    setMessage('')
    if (!status || !requireParentPassword()) return
    setSubmitting(true)
    try {
      const next = await apiClient.setIndependentLearnerAccess(
        learner.id, parentPassword, !status.independent_login_enabled,
      )
      setStatus(next)
      const enabled = next.independent_login_enabled
      setMessage(enabled
        ? 'Independent learner login is enabled.'
        : 'Independent learner login is disabled and active learner sessions were signed out.')
      onSaved(`${learner.name}'s independent login is ${enabled ? 'enabled' : 'disabled'}.`)
    } catch (requestError) {
      setError(requestError instanceof ApiError && requestError.status === 403
        ? 'Parent password verification failed.'
        : 'Independent learner login could not be updated.')
    } finally {
      setSubmitting(false)
    }
  }

  const revokeSessions = async () => {
    setError('')
    setMessage('')
    if (!requireParentPassword()) return
    setSubmitting(true)
    try {
      const next = await apiClient.revokeLearnerSessions(learner.id, parentPassword)
      setStatus(next)
      setMessage('All active learner sessions were signed out. The current PIN and login ID are unchanged.')
      onSaved(`${learner.name}'s active learner sessions were revoked.`)
    } catch (requestError) {
      setError(requestError instanceof ApiError && requestError.status === 403
        ? 'Parent password verification failed.'
        : 'Learner sessions could not be revoked.')
    } finally {
      setSubmitting(false)
    }
  }

  const copyLoginId = async () => {
    if (!status?.login_id) return
    try {
      await navigator.clipboard.writeText(status.login_id)
      setMessage('Learner login ID copied. Share it only with this learner.')
    } catch {
      setError('Copy was blocked by the browser. Select the login ID and copy it manually.')
    }
  }

  return (
    <Modal title={`Manage ${learner.name}'s PIN`} onClose={onClose}>
      <AuthFeedback>PIN changes require your parent password. The PIN is sent only to the API and is never saved in this browser.</AuthFeedback>
      <section className="learner-login-management" aria-label="Independent learner login">
        <h3>Independent Learner Login</h3>
        {loadingStatus ? <p role="status">Loading secure learner access…</p> : status?.login_id ? (
          <>
            <label><span>Learner Login ID</span><input value={status.login_id} readOnly aria-label="Learner Login ID" /></label>
            <div className="learner-login-management__actions">
              <button type="button" disabled={submitting} onClick={() => void copyLoginId()}>Copy Login ID</button>
              <button type="button" disabled={submitting} onClick={() => void rotateLoginId()}>Rotate Login ID</button>
              <button type="button" disabled={submitting} onClick={() => void toggleIndependentLogin()}>
                {status.independent_login_enabled ? 'Disable Independent Login' : 'Enable Independent Login'}
              </button>
              <button type="button" disabled={submitting} onClick={() => void revokeSessions()}>Sign Out Learner Sessions</button>
            </div>
            <small>{status.independent_login_enabled ? 'Independent login is enabled.' : 'Independent login is disabled.'}</small>
          </>
        ) : <p>Create a PIN to receive a private learner login ID.</p>}
      </section>
      <form className="learner-profile-form" onSubmit={submit} noValidate>
        <label>
          <span>Parent password</span>
          <input type="password" value={parentPassword} onChange={(event) => setParentPassword(event.target.value)} autoComplete="current-password" />
        </label>
        <label>
          <span>New six-digit learner PIN</span>
          <input type="password" inputMode="numeric" maxLength={6} value={pin} onChange={(event) => setPin(event.target.value.replace(/\D/g, '').slice(0, 6))} autoComplete="new-password" />
        </label>
        <label>
          <span>Confirm learner PIN</span>
          <input type="password" inputMode="numeric" maxLength={6} value={confirmPin} onChange={(event) => setConfirmPin(event.target.value.replace(/\D/g, '').slice(0, 6))} autoComplete="new-password" />
        </label>
        {message ? <AuthFeedback tone="success">{message}</AuthFeedback> : null}
        {error ? <AuthFeedback tone="error">{error}</AuthFeedback> : null}
        <button type="submit" className="parent-auth-button" disabled={submitting || !parentPassword}>{submitting ? 'Updating Access…' : 'Set or Reset PIN'}</button>
        <button type="button" className="learner-pin-disable" disabled={submitting} onClick={() => void disable()}>Disable Learner Access</button>
      </form>
    </Modal>
  )
}
