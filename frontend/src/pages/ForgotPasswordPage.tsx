import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { apiClient } from '../api/client'
import AuthCard from '../components/parent-auth/AuthCard'
import AuthFeedback from '../components/parent-auth/AuthFeedback'
import AuthField from '../components/parent-auth/AuthField'

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState(''); const [message, setMessage] = useState(''); const [loading, setLoading] = useState(false)
  const submit = async (event: FormEvent) => { event.preventDefault(); setLoading(true); try { setMessage((await apiClient.forgotPassword(email.trim().toLowerCase())).message) } catch { setMessage('If an eligible account exists, password reset instructions will be sent.') } finally { setLoading(false) } }
  return <AuthCard title="Reset Parent Password" subtitle="Request a short-lived, single-use recovery link." compact><AuthFeedback>For privacy, the response is the same whether or not an account exists.</AuthFeedback>{message ? <AuthFeedback tone="success">{message}</AuthFeedback> : null}<form className="parent-auth-form" onSubmit={submit}><AuthField label="Email Address" icon="✉" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" inputMode="email" /><button className="parent-auth-button" disabled={loading}>{loading ? 'Requesting…' : 'Send Reset Instructions'}</button></form><p className="parent-auth-card__footer"><Link to="/parent/sign-in">Return to sign in</Link></p></AuthCard>
}
