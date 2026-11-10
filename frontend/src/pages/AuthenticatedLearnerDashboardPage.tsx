import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiClient } from '../api/client'
import type { LearnerIdentity } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import ProgressBar from '../components/learner/ProgressBar'
import { useProgressAnalytics } from '../progress/useProgressAnalytics'

export default function AuthenticatedLearnerDashboardPage() {
  const [identity, setIdentity] = useState<LearnerIdentity | null>(null)
  const [error, setError] = useState('')
  const { logoutLearner } = useAuth()
  const navigate = useNavigate()
  const progress = useProgressAnalytics('learner')

  useEffect(() => {
    let active = true
    apiClient.learnerIdentity()
      .then((value) => { if (active) setIdentity(value) })
      .catch(() => { if (active) setError('Learner identity could not be verified.') })
    return () => { active = false }
  }, [])

  const signOut = async () => {
    await logoutLearner()
    navigate('/parent/sign-in', { replace: true, state: { learnerSignedOut: true } })
  }

  return (
    <>
      <section className="learner-session-banner" aria-live="polite">
        {identity ? (
          <div>
            <span>Verified learner session</span>
            <strong>{identity.learner.name} · Grade {identity.learner.grade}</strong>
            <small>Practice, Subjects and Mathematics are connected to your secure learner session.</small>
          </div>
        ) : <span>{error || 'Verifying learner identity…'}</span>}
        <button type="button" onClick={() => void signOut()}>Learner Sign Out</button>
      </section>
      <section className="dash analytics-dashboard" aria-labelledby="learner-performance-title">
        <div className="analytics-dashboard__head"><div><p>Released assessment analytics</p><h1 id="learner-performance-title">Your learning performance</h1><span>Scores appear only after parent review and release.</span></div><button type="button" onClick={() => navigate('/learner/progress')}>View full progress</button></div>
        {progress.loading ? <div className="learner-panel analytics-state" role="status">Loading your released results…</div> : null}
        {progress.error ? <div className="learner-panel analytics-state analytics-state--error" role="alert"><p>{progress.error}</p><button type="button" onClick={() => void progress.reload()}>Try again</button></div> : null}
        {!progress.loading && !progress.error && progress.summary ? <>
          <div className="analytics-metrics analytics-metrics--dashboard">
            <article><span aria-hidden="true">✅</span><strong>{progress.summary.completed_assessments}</strong><small>Released assessments</small></article>
            <article><span aria-hidden="true">📈</span><strong>{progress.summary.average_percentage === null ? '—' : `${progress.summary.average_percentage}%`}</strong><small>Average score</small></article>
            <article><span aria-hidden="true">🎯</span><strong>{progress.summary.latest_percentage === null ? '—' : `${progress.summary.latest_percentage}%`}</strong><small>Latest score</small></article>
          </div>
          {progress.summary.completed_assessments === 0 ? <div className="learner-panel analytics-empty"><span aria-hidden="true">📚</span><h2>No released results yet</h2><p>Complete a practice assessment, then ask your parent to mark, review and release it.</p><button type="button" className="learner-btn" onClick={() => navigate('/learner/practice')}>Start practice</button></div> : <div className="analytics-dashboard__grid">
            <section className="learner-panel"><h2>Subject performance</h2>{progress.subjects.slice(0, 4).map((item) => <div className="analytics-dashboard__subject" key={item.subject}><div><strong>{item.subject}</strong><small>{item.assessment_count} released</small></div><ProgressBar value={item.average_percentage} label={`${item.subject} average score`} /><b>{item.average_percentage}%</b></div>)}</section>
            <section className="learner-panel"><h2>Recent released results</h2>{progress.history.items.slice(0, 4).map((item) => <article className="analytics-dashboard__recent" key={item.assessment_id}><div><strong>{item.subject}</strong><small>{item.strand}</small></div><b>{item.percentage}%</b></article>)}</section>
          </div>}
        </> : null}
      </section>
    </>
  )
}
