import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { apiClient, ApiError } from '../api/client'
import AuthCard from '../components/parent-auth/AuthCard'
import AuthFeedback from '../components/parent-auth/AuthFeedback'
import AuthField from '../components/parent-auth/AuthField'

export default function ResetPasswordPage() {
  const [params] = useSearchParams(); const token = params.get('token') || ''; const [password, setPassword] = useState(''); const [message, setMessage] = useState(''); const [error, setError] = useState(''); const [loading, setLoading] = useState(false)
  const submit = async (event: FormEvent) => { event.preventDefault(); setError(''); if (!token) { setError('This reset link is invalid or expired.'); return } setLoading(true); try { setMessage((await apiClient.resetPassword(token, password)).message) } catch (reason) { setError(reason instanceof ApiError ? reason.message : 'The reset link is invalid or expired.') } finally { setLoading(false) } }
  return <AuthCard title="Choose a New Password" subtitle="Successful reset signs out existing parent and learner sessions." compact>{message ? <AuthFeedback tone="success">{message}</AuthFeedback> : null}{error ? <AuthFeedback tone="error">{error}</AuthFeedback> : null}<form className="parent-auth-form" onSubmit={submit}><AuthField label="New Password" icon="🔒" value={password} onChange={(event) => setPassword(event.target.value)} password autoComplete="new-password" /><button className="parent-auth-button" disabled={loading || Boolean(message)}>{loading ? 'Resetting…' : 'Reset Password'}</button></form><p className="parent-auth-card__footer"><Link to="/parent/sign-in">Sign in</Link></p></AuthCard>
}
