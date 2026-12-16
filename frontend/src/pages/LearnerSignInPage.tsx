import { useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { ArrowRightIcon, ShieldCheckIcon } from '../components/icons/Icons'
import AuthCard from '../components/parent-auth/AuthCard'
import AuthFeedback from '../components/parent-auth/AuthFeedback'
import AuthField from '../components/parent-auth/AuthField'

export default function LearnerSignInPage() {
  const location = useLocation()
  const state = location.state as { from?: string; sessionRequired?: boolean; signedOut?: boolean } | null
  const [loginId, setLoginId] = useState('')
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [cooldown, setCooldown] = useState(0)
  const [loading, setLoading] = useState(false)
  const { loginLearner } = useAuth()
  const navigate = useNavigate()

  useEffect(() => {
    if (cooldown <= 0) return
    const timer = window.setInterval(() => setCooldown((current) => Math.max(0, current - 1)), 1000)
    return () => window.clearInterval(timer)
  }, [cooldown])

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    const normalizedId = loginId.trim().toLowerCase()
    if (!/^[a-z0-9_-]{20,64}$/.test(normalizedId) || !/^\d{6}$/.test(pin)) {
      setError('Check your learner login ID and six-digit PIN, then try again.')
      return
    }
    setLoading(true)
    try {
      const user = await loginLearner(normalizedId, pin)
      if (user.role !== 'learner') throw new Error('Unexpected account role')
      navigate(state?.from?.startsWith('/learner/') ? state.from : '/learner/dashboard', { replace: true })
    } catch (requestError) {
      setPin('')
      if (requestError instanceof ApiError && requestError.status === 429) {
        const seconds = requestError.retryAfterSeconds || 60
        setCooldown(seconds)
        setError(`Too many sign-in attempts. Try again in about ${seconds} seconds.`)
      } else if (requestError instanceof ApiError && requestError.status === 403) {
        setError('Learner sign-in is unavailable. Ask a parent or guardian for help.')
      } else {
        setError('The learner login ID or PIN is incorrect.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthCard title="Learner Login" subtitle="Use the private login ID and PIN your parent gave you." icon="🚀" compact>
      {state?.signedOut ? <AuthFeedback tone="success">You signed out safely.</AuthFeedback> : null}
      {state?.sessionRequired ? <AuthFeedback>Your learner session ended. Sign in again to continue.</AuthFeedback> : null}
      <AuthFeedback><strong>Keep your login private.</strong> Ask your parent for help if you cannot sign in.</AuthFeedback>
      <form className="parent-auth-form learner-direct-form" onSubmit={(event) => void submit(event)} noValidate>
        <AuthField label="Learner Login ID" icon="★" value={loginId} onChange={(event) => setLoginId(event.target.value)} autoComplete="username" placeholder="lk_…" />
        <AuthField label="Six-digit PIN" icon="●" value={pin} onChange={(event) => setPin(event.target.value.replace(/\D/g, '').slice(0, 6))} password inputMode="numeric" autoComplete="current-password" placeholder="Enter your PIN" />
        {error ? <AuthFeedback tone="error">{error}</AuthFeedback> : null}
        <button className="parent-auth-button" type="submit" disabled={loading || cooldown > 0}>
          {loading ? 'Signing In…' : cooldown > 0 ? 'Please Wait…' : <>Start Learning <ArrowRightIcon size={18} /></>}
        </button>
      </form>
      <p className="parent-auth-card__footer">Need a parent? <Link to="/parent/sign-in">Parent Login</Link></p>
      <div className="parent-auth-secure"><ShieldCheckIcon size={28} /><div><strong>Parent-managed learner access</strong><span>Your parent can reset your PIN or sign out your sessions.</span></div></div>
    </AuthCard>
  )
}
