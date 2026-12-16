import { useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import { useParentDashboard } from '../parent-dashboard/useParentDashboard'

const learnerImages = ['/assets/girl-hero.png', '/assets/illus-science.png'] as const

function dateLabel(value: string) {
  return new Intl.DateTimeFormat('en-KE', {
    timeZone: 'Africa/Nairobi', day: 'numeric', month: 'short', year: 'numeric',
  }).format(new Date(value))
}

export default function ParentDashboardPage() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const state = useParentDashboard()
  const data = state.dashboard
  const selected = data?.selected_learner

  const signOut = () => {
    logout()
    navigate('/parent/sign-in', { replace: true, state: { signedOut: true } })
  }

  return <main className="parent-dashboard" aria-labelledby="parent-dashboard-title">
    <header className="parent-dashboard__header">
      <div><p>Parent learning overview</p><h1 id="parent-dashboard-title">Welcome, {data?.parent.full_name || 'Parent'}</h1><span>Review learner progress and submitted work from one secure workspace.</span></div>
      <nav aria-label="Parent dashboard actions"><button className="parent-dashboard__action--primary" type="button" onClick={() => navigate('/parent/select-learner')}>Manage Learners</button><button type="button" onClick={() => navigate('/parent/assignments')}>Assignments</button><button type="button" onClick={() => navigate('/parent/assessments')}>Assessment Review</button><button type="button" onClick={() => navigate('/parent/ai-controls')}>AI Controls</button><button type="button" onClick={() => navigate('/parent/ai-usage')}>AI Usage</button><button type="button" onClick={() => navigate('/parent/privacy')}>Privacy & Consent</button><button type="button" onClick={() => navigate('/parent/security')}>Security</button><button className="parent-dashboard__action--signout" type="button" onClick={signOut}>Sign Out</button></nav>
    </header>

    {(location.state as { registrationSuccess?: boolean } | null)?.registrationSuccess ? <div className="parent-dashboard__success" role="status">Your parent account was created and verified successfully.</div> : null}
    {state.error ? <div className="parent-dashboard__error" role="alert"><span>{state.error}</span><button type="button" onClick={() => void state.reload()}>Try Again</button></div> : null}
    {state.loading && !data ? <div className="parent-dashboard__skeleton" role="status" aria-label="Loading parent dashboard"><span /><span /><span /></div> : null}

    {data && data.learners.length === 0 && !state.loading ? <section className="parent-dashboard__empty">
      <span aria-hidden="true">🌱</span><h2>No learners yet</h2><p>Add the first learner profile to begin parent-managed practice and released progress tracking.</p><button type="button" onClick={() => navigate('/parent/select-learner', { state: { openCreate: true } })}>Add Your First Learner</button>
    </section> : null}

    {data && data.learners.length > 0 ? <>
      <section className="parent-dashboard__learners" aria-labelledby="owned-learners-title">
        <div className="parent-dashboard__section-head"><div><p>Your family</p><h2 id="owned-learners-title">Owned learner profiles</h2></div><label>Learner<select value={selected?.id ?? ''} onChange={(event) => state.selectLearner(Number(event.target.value))}>{data.learners.map((learner) => <option key={learner.id} value={learner.id}>{learner.name} · Grade {learner.grade}</option>)}</select></label></div>
        <div className="parent-dashboard__learner-grid">{data.learners.map((learner, index) => <button type="button" className={selected?.id === learner.id ? 'is-selected' : ''} aria-pressed={selected?.id === learner.id} key={learner.id} onClick={() => state.selectLearner(learner.id)}><img src={learnerImages[index % learnerImages.length]} alt="" /><span><strong>{learner.name}</strong><small>Grade {learner.grade}{learner.age_group ? ` · ${learner.age_group}` : ''}</small></span><em>{selected?.id === learner.id ? 'Viewing' : 'View dashboard'}</em></button>)}</div>
      </section>

      {state.loading || !selected || !data.progress ? <div className="parent-dashboard__selection-loading" role="status">Loading {selected?.name || 'learner'} dashboard…</div> : <>
        <section className="parent-dashboard__metrics" aria-label={`${selected.name} released assessment summary`}>
          <article><span aria-hidden="true">✅</span><div><small>Released assessments</small><strong>{data.progress.completed_assessments}</strong></div></article>
          <article><span aria-hidden="true">📈</span><div><small>Average performance</small><strong>{data.progress.average_percentage === null ? '—' : `${data.progress.average_percentage}%`}</strong></div></article>
          <article><span aria-hidden="true">🎯</span><div><small>Latest released score</small><strong>{data.progress.latest_percentage === null ? '—' : `${data.progress.latest_percentage}%`}</strong></div></article>
        </section>

        <div className="parent-dashboard__columns">
          <section className="parent-dashboard__panel" aria-labelledby="review-status-title">
            <div className="parent-dashboard__section-head"><div><p>Action centre</p><h2 id="review-status-title">Assessment review status</h2></div><button type="button" onClick={() => navigate(`/parent/assessments?student_id=${selected.id}`)}>View all</button></div>
            <div className="parent-dashboard__review-counts">
              <article><strong>{data.review_counts.submitted}</strong><span>Awaiting marking</span></article>
              <article><strong>{data.review_counts.marking_failed}</strong><span>Marking failed</span></article>
              <article><strong>{data.review_counts.needs_review}</strong><span>Awaiting review</span></article>
              <article><strong>{data.review_counts.marked}</strong><span>Ready for release</span></article>
              {data.review_counts.marking ? <article><strong>{data.review_counts.marking}</strong><span>Marking in progress</span></article> : null}
            </div>
            {data.review_queue.items.length ? <div className="parent-dashboard__queue">{data.review_queue.items.map((item) => <article key={item.assessment_id}><div><span className={`assessment-status assessment-status--${item.status}`}>{item.status.replace('_', ' ')}</span><strong>{item.subject} · {item.strand}</strong><small>{item.submitted_at ? `Submitted ${dateLabel(item.submitted_at)}` : 'Submitted date unavailable'}</small></div><button type="button" onClick={() => navigate(`/parent/assessments/${item.assessment_id}`)}>Review</button></article>)}</div> : <div className="parent-dashboard__inline-empty"><span aria-hidden="true">✓</span><p>No assessments currently need parent action.</p></div>}
            {data.review_queue.next_cursor ? <button type="button" className="parent-dashboard__more" disabled={state.loadingMore} onClick={() => void state.loadMore()}>{state.loadingMore ? 'Loading…' : 'Load more review items'}</button> : null}
          </section>

          <section className="parent-dashboard__panel" aria-labelledby="recent-results-title">
            <div className="parent-dashboard__section-head"><div><p>Released results only</p><h2 id="recent-results-title">Recent assessment results</h2></div><button type="button" onClick={() => navigate(`/parent/progress?student_id=${selected.id}`)}>Detailed progress</button></div>
            {data.recent_released.length ? <div className="parent-dashboard__results">{data.recent_released.map((item) => <article key={item.assessment_id}><div><strong>{item.subject}</strong><small>{item.strand} · Released {dateLabel(item.released_at)}</small></div><b>{item.percentage}%</b></article>)}</div> : <div className="parent-dashboard__inline-empty"><span aria-hidden="true">📚</span><p>No released results yet. Submitted scores remain private until parent review and release.</p></div>}
          </section>
        </div>
      </>}
    </> : null}
  </main>
}
