import { useEffect } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import ProgressAnalyticsView from '../components/progress/ProgressAnalyticsView'
import { useLearnerSelection } from '../learners/LearnerSelectionContext'
import { useProgressAnalytics } from '../progress/useProgressAnalytics'
import { useAuth } from '../auth/AuthContext'

export default function ParentProgressPage() {
  const { user, logout } = useAuth()
  const { learners, selectedLearner, status, error: learnerError, refreshLearners, selectLearner } = useLearnerSelection()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const progress = useProgressAnalytics('parent', selectedLearner?.id)

  useEffect(() => { void refreshLearners() }, [refreshLearners])
  useEffect(() => {
    const requested = Number(searchParams.get('student_id'))
    if (Number.isInteger(requested) && requested > 0 && learners.some((learner) => learner.id === requested)) selectLearner(requested)
  }, [learners, searchParams, selectLearner])

  return <main className="parent-workflow parent-progress" aria-labelledby="parent-progress-title">
    <header className="parent-workflow__header"><div><p>Parent progress workspace</p><h1 id="parent-progress-title">Learner Progress</h1><span>Signed in as {user?.full_name}</span></div><div><button type="button" onClick={() => navigate('/parent/dashboard')}>Dashboard</button><button type="button" onClick={() => navigate('/parent/assessments')}>Assessments</button><button type="button" onClick={() => navigate('/parent/select-learner')}>Learners</button><button type="button" onClick={() => { logout(); navigate('/parent/sign-in') }}>Sign Out</button></div></header>
    <section className="parent-workflow__panel">
      <div className="parent-workflow__filters"><label htmlFor="progress-learner">Learner</label><select id="progress-learner" value={selectedLearner?.id ?? ''} onChange={(event) => selectLearner(Number(event.target.value))}><option value="">Select one learner</option>{learners.map((learner) => <option key={learner.id} value={learner.id}>{learner.name} · Grade {learner.grade}</option>)}</select></div>
      {status === 'loading' || status === 'idle' ? <p role="status">Loading learner profiles…</p> : null}
      {learnerError ? <div className="parent-workflow__error" role="alert">{learnerError}</div> : null}
      {status === 'ready' && learners.length === 0 ? <div className="parent-workflow__empty"><span aria-hidden="true">🌱</span><h2>No learners yet</h2><p>Add a learner profile before viewing progress.</p></div> : null}
      {status === 'ready' && learners.length > 0 && !selectedLearner ? <div className="parent-workflow__empty"><span aria-hidden="true">👤</span><h2>Select one learner</h2><p>Progress is always scoped to one owned learner. Siblings are never combined.</p></div> : null}
      {selectedLearner && progress.loading ? <p role="status">Loading {selectedLearner.name}&rsquo;s released progress…</p> : null}
      {selectedLearner && progress.error ? <div className="parent-workflow__error" role="alert"><span>{progress.error}</span><button type="button" onClick={() => void progress.reload()}>Try again</button></div> : null}
    </section>
    {selectedLearner && !progress.loading && !progress.error && progress.summary ? <div className="parent-progress__analytics"><ProgressAnalyticsView
      summary={progress.summary} subjects={progress.subjects} strands={progress.strands}
      history={progress.history.items} nextCursor={progress.history.next_cursor} trend={progress.trend}
      subject={progress.subject} period={progress.period} loadingMore={progress.loadingMore}
      onSubjectChange={progress.setSubject} onPeriodChange={progress.setPeriod}
      onLoadMore={() => void progress.loadMore()}
      onOpenAssessment={(assessmentId) => navigate(`/parent/assessments/${assessmentId}`)}
    /></div> : null}
  </main>
}
