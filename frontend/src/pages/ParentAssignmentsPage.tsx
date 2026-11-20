import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { apiClient } from '../api/client'
import type { AssignmentStatus, AssignmentSummary, Student } from '../api/types'
import { ASSIGNMENT_STATUSES, assignmentDate, assignmentError } from '../assignments/assignment'
import AssignmentStatusBadge from '../components/parent-assignments/AssignmentStatusBadge'
import { useAuth } from '../auth/AuthContext'

const PAGE_SIZE = 8

export default function ParentAssignmentsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [learners, setLearners] = useState<Student[]>([])
  const [items, setItems] = useState<AssignmentSummary[]>([])
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [studentId, setStudentId] = useState(searchParams.get('student_id') || '')
  const [status, setStatus] = useState(searchParams.get('status') || '')
  const [subject, setSubject] = useState(searchParams.get('subject') || '')
  const [due, setDue] = useState(searchParams.get('due') || '')
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const requestSequence = useRef(0)
  const navigate = useNavigate()
  const { user, logout } = useAuth()

  const load = useCallback(async (cursor?: string) => {
    const sequence = ++requestSequence.current
    cursor ? setLoadingMore(true) : setLoading(true)
    setError('')
    try {
      const page = await apiClient.parentAssignments({
        studentId: studentId ? Number(studentId) : undefined,
        status: status ? status as AssignmentStatus : undefined,
        subject: subject.trim() || undefined,
        due: due ? due as 'overdue' | 'upcoming' | 'none' : undefined,
        cursor,
        limit: PAGE_SIZE,
      })
      if (sequence !== requestSequence.current) return
      setItems((current) => cursor ? [...current, ...page.items] : page.items)
      setNextCursor(page.next_cursor)
    } catch (caught) {
      if (sequence === requestSequence.current) setError(assignmentError(caught, 'Assignments could not be loaded. Please retry.'))
    } finally {
      if (sequence === requestSequence.current) { setLoading(false); setLoadingMore(false) }
    }
  }, [due, status, studentId, subject])

  useEffect(() => {
    let active = true
    void apiClient.listStudents()
      .then((value) => { if (active) setLearners(value) })
      .catch((caught) => { if (active) setError(assignmentError(caught, 'Learners could not be loaded.')) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    const params = new URLSearchParams()
    if (studentId) params.set('student_id', studentId)
    if (status) params.set('status', status)
    if (subject.trim()) params.set('subject', subject.trim())
    if (due) params.set('due', due)
    setSearchParams(params, { replace: true })
    void load()
  }, [due, load, setSearchParams, status, studentId, subject])

  const signOut = () => { logout(); navigate('/parent/sign-in', { replace: true }) }

  return <main className="parent-workflow assignment-page" aria-labelledby="assignments-title">
    <header className="parent-workflow__header"><div><p>Parent assignment workspace</p><h1 id="assignments-title">Assignments</h1><span>Signed in as {user?.full_name}. Create, publish and manage real CBC activities.</span></div><div><button type="button" onClick={() => navigate('/parent/dashboard')}>Dashboard</button><button type="button" onClick={() => navigate('/parent/assessments')}>Assessment Review</button><button type="button" onClick={signOut}>Sign Out</button></div></header>

    <section className="assignment-directory__intro">
      <div><span aria-hidden="true">📝</span><div><h2>Parent-managed practice</h2><p>Draft an activity first. Questions are generated only when you publish.</p></div></div>
      <button type="button" className="assignment-button assignment-button--primary" onClick={() => navigate('/parent/assignments/new')}>Create Assignment</button>
    </section>

    <section className="parent-workflow__panel">
      <div className="assignment-filters" aria-label="Assignment filters">
        <label>Learner<select value={studentId} onChange={(event) => setStudentId(event.target.value)}><option value="">All learners</option>{learners.map((learner) => <option key={learner.id} value={learner.id}>{learner.name} · Grade {learner.grade}</option>)}</select></label>
        <label>Status<select value={status} onChange={(event) => setStatus(event.target.value)}><option value="">All statuses</option>{ASSIGNMENT_STATUSES.map((item) => <option key={item} value={item}>{item === 'assigned' ? 'Published' : item[0].toUpperCase() + item.slice(1)}</option>)}</select></label>
        <label>Due<select value={due} onChange={(event) => setDue(event.target.value)}><option value="">Any due date</option><option value="upcoming">Upcoming</option><option value="overdue">Overdue</option><option value="none">No due date</option></select></label>
        <label>Subject<input value={subject} maxLength={120} placeholder="e.g. Mathematics" onChange={(event) => setSubject(event.target.value)} /></label>
      </div>

      {loading ? <div className="assignment-skeleton" role="status" aria-label="Loading assignments"><span /><span /><span /></div> : null}
      {error ? <div className="parent-workflow__error" role="alert"><span>{error}</span><button type="button" onClick={() => void load()}>Try Again</button></div> : null}
      {!loading && !error && items.length === 0 ? <div className="parent-workflow__empty"><span aria-hidden="true">📚</span><h2>No assignments found</h2><p>{learners.length ? 'Try another filter or create the first assignment draft.' : 'Add a learner profile before creating an assignment.'}</p><button type="button" onClick={() => navigate(learners.length ? '/parent/assignments/new' : '/parent/select-learner')}>{learners.length ? 'Create Assignment' : 'Manage Learners'}</button></div> : null}

      {!loading && items.length ? <div className="assignment-list">{items.map((assignment) => <article className="assignment-card" key={assignment.id}>
        <div className="assignment-card__top"><AssignmentStatusBadge status={assignment.status} />{assignment.is_overdue ? <span className="assignment-flag assignment-flag--danger">Overdue</span> : null}{assignment.is_late_submission ? <span className="assignment-flag">Submitted late</span> : null}</div>
        <h2>{assignment.title}</h2><p className="assignment-card__learner">{assignment.learner_name} · Grade {assignment.grade}</p>
        <dl><div><dt>Subject</dt><dd>{assignment.subject}</dd></div><div><dt>Topic</dt><dd>{assignment.strand}</dd></div><div><dt>Due</dt><dd>{assignmentDate(assignment.due_at)}</dd></div><div><dt>Created</dt><dd>{assignmentDate(assignment.created_at)}</dd></div></dl>
        <button type="button" onClick={() => navigate(`/parent/assignments/${assignment.id}`)}>View Assignment</button>
      </article>)}</div> : null}
      {nextCursor ? <button type="button" className="assignment-load-more" disabled={loadingMore} onClick={() => void load(nextCursor)}>{loadingMore ? 'Loading…' : 'Load More Assignments'}</button> : null}
    </section>
  </main>
}
