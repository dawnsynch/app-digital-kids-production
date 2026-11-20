import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import type { LearnerAssignmentDetail } from '../api/types'
import {
  learnerAssignmentActionLabel,
  learnerAssignmentDate,
  learnerAssignmentError,
  learnerAssignmentRequestId,
  learnerAssignmentStatusLabel,
} from '../assignments/learnerAssignment'

export default function LearnerAssignmentDetailPage() {
  const { assignmentId } = useParams()
  const numericId = Number(assignmentId)
  const [assignment, setAssignment] = useState<LearnerAssignmentDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState('')
  const startRequestId = useRef<string | null>(null)
  const navigate = useNavigate()

  const load = useCallback(async (preserveError = false) => {
    if (!Number.isInteger(numericId) || numericId < 1) {
      setLoading(false)
      setError('This assignment link is invalid.')
      return
    }
    setLoading(true)
    if (!preserveError) setError('')
    try {
      setAssignment(await apiClient.learnerAssignment(numericId))
    } catch (caught) {
      setAssignment(null)
      setError(learnerAssignmentError(caught, 'This assignment could not be loaded.'))
    } finally {
      setLoading(false)
    }
  }, [numericId])

  useEffect(() => { void load() }, [load])

  const openExisting = (current: LearnerAssignmentDetail) => {
    if (!current.assessment_id) return
    navigate(`/learner/practice/${current.assessment_id}`, {
      state: { assignmentId: current.id, assignmentTitle: current.title, assignmentLate: current.is_late_submission },
    })
  }

  const takeAction = async () => {
    if (!assignment?.next_action) return
    if (assignment.next_action === 'view_submission' || assignment.next_action === 'view_feedback') {
      openExisting(assignment)
      return
    }
    startRequestId.current ||= learnerAssignmentRequestId()
    setStarting(true)
    setError('')
    try {
      const result = await apiClient.startLearnerAssignment(assignment.id, startRequestId.current)
      startRequestId.current = null
      navigate(result.practice_path, {
        state: { assignmentId: result.assignment.id, assignmentTitle: result.assignment.title, assignmentLate: result.assignment.is_late_submission },
      })
    } catch (caught) {
      setError(learnerAssignmentError(caught, 'The assignment could not be started. Please retry.'))
      if (!(caught instanceof ApiError) || [409, 503].includes(caught.status)) await load(true)
    } finally {
      setStarting(false)
    }
  }

  if (loading && !assignment) return <div className="learner-assignment-state" role="status">Loading assignment…</div>
  if (!assignment) return <div className="learner-assignment-state learner-assignment-state--error" role="alert"><h1>Assignment unavailable</h1><p>{error}</p><div><button type="button" onClick={() => void load()}>Try Again</button><button type="button" onClick={() => navigate('/learner/assignments')}>Back to Assignments</button></div></div>

  return <section className="learner-assignments learner-assignment-detail" aria-labelledby="learner-assignment-title">
    <header className="learner-assignments__hero"><div><p>{assignment.subject} · {assignment.strand}</p><h1 id="learner-assignment-title">{assignment.title}</h1><span>Grade {assignment.grade} · Term {assignment.term}</span></div><button type="button" onClick={() => navigate('/learner/assignments')}>All Assignments</button></header>
    {error ? <div className="learner-assignment-state learner-assignment-state--error" role="alert"><p>{error}</p><button type="button" onClick={() => void load()}>Reload Latest</button></div> : null}
    <article className="learner-panel learner-assignment-detail__card">
      <div className="learner-assignment-card__top"><span className={`learner-assignment-status learner-assignment-status--${assignment.status}`}>{learnerAssignmentStatusLabel(assignment.status)}</span>{assignment.is_overdue ? <span className="learner-assignment-flag learner-assignment-flag--danger">Overdue — late work is allowed</span> : null}{assignment.is_late_submission ? <span className="learner-assignment-flag">Submitted late</span> : null}</div>
      <dl className="learner-assignment-detail__facts"><div><dt>Due</dt><dd>{learnerAssignmentDate(assignment.due_at)}</dd></div><div><dt>Questions</dt><dd>{assignment.question_count}</dd></div><div><dt>Difficulty</dt><dd>{assignment.difficulty}</dd></div><div><dt>Assessment status</dt><dd>{assignment.assessment_status.replace('_', ' ')}</dd></div></dl>
      <section><h2>Instructions</h2><p>{assignment.instructions || 'Complete every question and review your work before submitting.'}</p></section>
      {assignment.next_action ? <button type="button" className="learner-assignment-primary" disabled={starting} onClick={() => void takeAction()}>{starting ? 'Opening Assignment…' : learnerAssignmentActionLabel(assignment.next_action)}</button> : <p className="learner-assignment-readonly">This assignment is read-only and has no available action.</p>}
    </article>
  </section>
}
