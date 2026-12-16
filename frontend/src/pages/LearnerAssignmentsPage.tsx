import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { apiClient } from '../api/client'
import type { LearnerAssignmentStatus, LearnerAssignmentSummary } from '../api/types'
import {
  LEARNER_ASSIGNMENT_STATUSES,
  learnerAssignmentActionLabel,
  learnerAssignmentDate,
  learnerAssignmentError,
  learnerAssignmentStatusLabel,
} from '../assignments/learnerAssignment'

const PAGE_SIZE = 8

export default function LearnerAssignmentsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [items, setItems] = useState<LearnerAssignmentSummary[]>([])
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [status, setStatus] = useState(searchParams.get('status') || '')
  const [subject, setSubject] = useState(searchParams.get('subject') || '')
  const [due, setDue] = useState(searchParams.get('due') || '')
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const requestSequence = useRef(0)
  const navigate = useNavigate()

  const load = useCallback(async (cursor?: string) => {
    const sequence = ++requestSequence.current
    cursor ? setLoadingMore(true) : setLoading(true)
    setError('')
    try {
      const page = await apiClient.learnerAssignments({
        status: status ? status as LearnerAssignmentStatus : undefined,
        subject: subject.trim() || undefined,
        due: due ? due as 'overdue' | 'upcoming' | 'none' : undefined,
        cursor,
        limit: PAGE_SIZE,
      })
      if (sequence !== requestSequence.current) return
      setItems((current) => {
        if (!cursor) return page.items
        const byId = new Map(current.map((item) => [item.id, item]))
        page.items.forEach((item) => byId.set(item.id, item))
        return [...byId.values()]
      })
      setNextCursor(page.next_cursor)
    } catch (caught) {
      if (sequence === requestSequence.current) setError(learnerAssignmentError(caught))
    } finally {
      if (sequence === requestSequence.current) {
        setLoading(false)
        setLoadingMore(false)
      }
    }
  }, [due, status, subject])

  useEffect(() => {
    const params = new URLSearchParams()
    if (status) params.set('status', status)
    if (subject.trim()) params.set('subject', subject.trim())
    if (due) params.set('due', due)
    setSearchParams(params, { replace: true })
    void load()
  }, [due, load, setSearchParams, status, subject])

  return <section className="learner-assignments" aria-labelledby="learner-assignments-title">
    <header className="learner-assignments__hero">
      <div><p>Your learning plan</p><h1 id="learner-assignments-title">Assignments</h1><span>Activities published for your secure learner account.</span></div>
      <button type="button" onClick={() => navigate('/learner/dashboard')}>Back to Dashboard</button>
    </header>

    <section className="learner-panel learner-assignment-directory">
      <div className="learner-assignment-filters" aria-label="Assignment filters">
        <label>Status<select value={status} onChange={(event) => setStatus(event.target.value)}><option value="">All statuses</option>{LEARNER_ASSIGNMENT_STATUSES.map((item) => <option key={item} value={item}>{learnerAssignmentStatusLabel(item)}</option>)}</select></label>
        <label>Due<select value={due} onChange={(event) => setDue(event.target.value)}><option value="">Any due date</option><option value="upcoming">Upcoming</option><option value="overdue">Overdue</option><option value="none">No due date</option></select></label>
        <label>Subject<input value={subject} maxLength={120} placeholder="e.g. Mathematics" onChange={(event) => setSubject(event.target.value)} /></label>
      </div>

      {loading ? <div className="learner-assignment-skeleton" role="status" aria-label="Loading assignments"><span /><span /><span /></div> : null}
      {error ? <div className="learner-assignment-state learner-assignment-state--error" role="alert"><p>{error}</p><button type="button" onClick={() => void load()}>Try Again</button></div> : null}
      {!loading && !error && items.length === 0 ? <div className="learner-assignment-state"><span aria-hidden="true">📚</span><h2>No assignments found</h2><p>There are no published assignments matching these filters.</p><button type="button" onClick={() => { setStatus(''); setSubject(''); setDue('') }}>Clear Filters</button></div> : null}

      {!loading && items.length > 0 ? <div className="learner-assignment-list">{items.map((assignment) => <article className="learner-assignment-card" key={assignment.id}>
        <div className="learner-assignment-card__top"><span className={`learner-assignment-status learner-assignment-status--${assignment.status}`}>{learnerAssignmentStatusLabel(assignment.status)}</span>{assignment.is_overdue ? <span className="learner-assignment-flag learner-assignment-flag--danger">Overdue</span> : null}{assignment.is_late_submission ? <span className="learner-assignment-flag">Submitted late</span> : null}</div>
        <h2>{assignment.title}</h2><p>{assignment.subject} · {assignment.strand}</p>
        <dl><div><dt>Questions</dt><dd>{assignment.question_count}</dd></div><div><dt>Difficulty</dt><dd>{assignment.difficulty}</dd></div><div><dt>Due</dt><dd>{learnerAssignmentDate(assignment.due_at)}</dd></div></dl>
        <button type="button" onClick={() => navigate(`/learner/assignments/${assignment.id}`)}>{learnerAssignmentActionLabel(assignment.next_action)}</button>
      </article>)}</div> : null}
      {nextCursor ? <button type="button" className="learner-assignment-load-more" disabled={loadingMore} onClick={() => void load(nextCursor)}>{loadingMore ? 'Loading…' : 'Load More Assignments'}</button> : null}
    </section>
  </section>
}
