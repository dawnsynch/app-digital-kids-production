import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiClient, ApiError } from '../api/client'
import type { ConsentPurpose, PrivacyNotice, PrivacyRequestRecord, PrivacyStatus } from '../api/types'

const CORE_PURPOSES: ConsentPurpose[] = ['learner_profile', 'academic_learning', 'learning_history']
const PURPOSE_LABELS: Record<ConsentPurpose, string> = {
  learner_profile: 'Create and manage the learner profile', academic_learning: 'Provide Practice, lessons and assignments',
  learning_history: 'Store submissions, feedback and learning history', external_ai: 'Process required learning content with the configured AI provider',
  bible_learning: 'Provide optional Bible Learning content',
}

export default function ParentPrivacyPage() {
  const [notice, setNotice] = useState<PrivacyNotice | null>(null)
  const [status, setStatus] = useState<PrivacyStatus | null>(null)
  const [requests, setRequests] = useState<PrivacyRequestRecord[]>([])
  const [studentId, setStudentId] = useState<number | null>(null)
  const [purposes, setPurposes] = useState<ConsentPurpose[]>([...CORE_PURPOSES])
  const [declared, setDeclared] = useState(false)
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const load = async () => {
    try {
      const [nextNotice, nextStatus, nextRequests] = await Promise.all([apiClient.privacyNotice(), apiClient.parentPrivacyStatus(), apiClient.privacyRequests()])
      setNotice(nextNotice); setStatus(nextStatus); setRequests(nextRequests)
      setStudentId((current) => current ?? nextStatus.learners[0]?.student_id ?? null)
    } catch { setError('Privacy settings could not be loaded.') }
  }
  useEffect(() => { void load() }, [])
  const learner = useMemo(() => status?.learners.find((item) => item.student_id === studentId) ?? null, [status, studentId])
  const toggle = (purpose: ConsentPurpose) => setPurposes((items) => items.includes(purpose) ? items.filter((item) => item !== purpose) : [...items, purpose])

  const grant = async () => {
    if (!notice || !studentId || !declared || !password) { setError('Select a learner, affirm guardian authority and enter your password.'); return }
    try {
      await apiClient.grantGuardianConsent({ student_id: studentId, parent_password: password, guardian_declaration: declared, privacy_notice_version: notice.privacy_notice_version, consent_statement_version: notice.consent_statement_version, purposes })
      setPassword(''); setMessage('Guardian authorization was recorded.'); setError(''); await load()
    } catch (reason) { setError(reason instanceof ApiError ? reason.message : 'Authorization could not be recorded.') }
  }
  const withdraw = async () => {
    if (!studentId || !password || !purposes.length) { setError('Select purposes and enter your password.'); return }
    try { await apiClient.withdrawGuardianConsent(studentId, password, purposes); setPassword(''); setMessage('Consent was withdrawn and active learner sessions were revoked.'); setError(''); await load() }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : 'Consent could not be withdrawn.') }
  }
  const requestPrivacyAction = async (requestType: 'learner_export' | 'learner_deletion') => {
    if (!studentId || !password) { setError('Select a learner and enter your password.'); return }
    try { await apiClient.createPrivacyRequest(studentId, requestType, password); setPassword(''); setMessage(requestType === 'learner_export' ? 'The learner export is ready.' : 'The learner is restricted while deletion is reviewed.'); setError(''); await load() }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : 'The privacy request could not be created.') }
  }
  const download = async (requestId: number) => {
    const payload = await apiClient.learnerDataExport(requestId)
    const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }))
    const anchor = document.createElement('a'); anchor.href = url; anchor.download = `digital-kids-learner-export-${requestId}.json`; anchor.click(); URL.revokeObjectURL(url)
  }

  return <main className="security-privacy-page" aria-labelledby="privacy-title">
    <header><div><p>Guardian control and child data</p><h1 id="privacy-title">Privacy & Consent</h1><span>Review current purposes, withdraw authorization, and request export or deletion review.</span></div><button type="button" onClick={() => navigate('/parent/dashboard')}>Dashboard</button></header>
    {message ? <div className="security-privacy-message" role="status">{message}</div> : null}{error ? <div className="security-privacy-error" role="alert">{error}</div> : null}
    {notice ? <section className="security-privacy-card privacy-notice"><p>Notice version {notice.privacy_notice_version}</p><h2>{notice.title}</h2><p>{notice.summary}</p><p>{notice.ai_notice}</p><p>{notice.retention_notice}</p><strong>{notice.verification_notice}</strong></section> : <p role="status">Loading privacy notice…</p>}
    <section className="security-privacy-card"><h2>Guardian Authorization</h2>
      {status?.learners.length ? <><label>Learner<select value={studentId ?? ''} onChange={(event) => setStudentId(Number(event.target.value))}>{status.learners.map((item) => <option key={item.student_id} value={item.student_id}>{item.name}</option>)}</select></label><p>Current purposes: {learner?.active_purposes.length ? learner.active_purposes.map((item) => PURPOSE_LABELS[item]).join('; ') : 'No current authorization recorded.'}</p>
      <fieldset><legend>Choose processing purposes</legend>{notice?.purposes.map((purpose) => <label className="privacy-purpose" key={purpose}><input type="checkbox" checked={purposes.includes(purpose)} onChange={() => toggle(purpose)} /> <span>{PURPOSE_LABELS[purpose]}</span></label>)}</fieldset>
      <label className="privacy-purpose"><input type="checkbox" checked={declared} onChange={(event) => setDeclared(event.target.checked)} /><span>I affirm that I am the learner’s parent or authorized guardian and have reviewed this notice.</span></label>
      <label>Parent password<input type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} /></label><div className="security-privacy-actions"><button type="button" onClick={() => void grant()}>Record Authorization</button><button className="security-danger-button" type="button" onClick={() => void withdraw()}>Withdraw Selected</button></div></> : <p>Add a learner before managing child-data authorization.</p>}
    </section>
    <section className="security-privacy-card"><h2>Privacy Requests</h2><p>Exports are prepared immediately. Deletion requests restrict learning first and remain pending until relational and approved retention checks are completed.</p><div className="security-privacy-actions"><button type="button" onClick={() => void requestPrivacyAction('learner_export')}>Request Data Export</button><button className="security-danger-button" type="button" onClick={() => void requestPrivacyAction('learner_deletion')}>Request Learner Deletion</button></div>
      <div className="privacy-request-list">{requests.map((item) => <article key={item.id}><div><strong>{item.request_type.replace('_', ' ')}</strong><span>{item.status}</span>{item.restriction_reason ? <small>{item.restriction_reason}</small> : null}</div>{item.request_type === 'learner_export' && item.status === 'completed' ? <button type="button" onClick={() => void download(item.id)}>Download JSON</button> : null}</article>)}</div>
    </section>
  </main>
}
