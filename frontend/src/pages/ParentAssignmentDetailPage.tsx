import { useCallback, useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import type { AssignmentDetail } from '../api/types'
import { assignmentDate, assignmentError, assignmentRequestId } from '../assignments/assignment'
import AssignmentDialog from '../components/parent-assignments/AssignmentDialog'
import AssignmentStatusBadge from '../components/parent-assignments/AssignmentStatusBadge'

export default function ParentAssignmentDetailPage() {
  const { assignmentId } = useParams()
  const numericId = Number(assignmentId)
  const navigate = useNavigate()
  const location = useLocation()
  const [assignment, setAssignment] = useState<AssignmentDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [acting, setActing] = useState(false)
  const [error, setError] = useState('')
  const [publishDialog, setPublishDialog] = useState(false)
  const [cancelDialog, setCancelDialog] = useState(false)
  const [cancelReason, setCancelReason] = useState('')
  const [knownPublishFailure, setKnownPublishFailure] = useState(false)
  const publishRequestId = useRef(assignmentRequestId('publish'))
  const cancelRequestId = useRef(assignmentRequestId('cancel'))

  const load = useCallback(async () => {
    if (!Number.isInteger(numericId) || numericId < 1) return
    setLoading(true); setError('')
    try { setAssignment(await apiClient.parentAssignment(numericId)) }
    catch (caught) { setError(assignmentError(caught, 'Assignment details could not be loaded.')) }
    finally { setLoading(false) }
  }, [numericId])

  useEffect(() => { void load() }, [load])

  const publish = async () => {
    if (!assignment || acting) return
    if (knownPublishFailure) {
      publishRequestId.current = assignmentRequestId('publish')
      setKnownPublishFailure(false)
    }
    setActing(true); setError('')
    try {
      const updated = await apiClient.publishParentAssignment(assignment.id, publishRequestId.current, assignment.version)
      setAssignment(updated); setPublishDialog(false)
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 503) setKnownPublishFailure(true)
      const message = assignmentError(caught, 'The assignment could not be published.')
      setPublishDialog(false)
      await load()
      setError(message)
    } finally { setActing(false) }
  }

  const cancel = async () => {
    if (!assignment || acting) return
    setActing(true); setError('')
    try {
      const updated = await apiClient.cancelParentAssignment(assignment.id, cancelRequestId.current, assignment.version, cancelReason.trim() || undefined)
      setAssignment(updated); setCancelDialog(false)
    } catch (caught) {
      const message = assignmentError(caught, 'The assignment could not be cancelled.')
      setCancelDialog(false)
      await load()
      setError(message)
    } finally { setActing(false) }
  }

  if (!Number.isInteger(numericId) || numericId < 1) return <main className="parent-workflow"><div role="alert">This assignment link is invalid.</div></main>
  if (loading && !assignment) return <main className="parent-workflow assignment-page"><p role="status">Loading assignment details…</p></main>
  if (error && !assignment) return <main className="parent-workflow assignment-page"><div className="parent-workflow__error" role="alert"><span>{error}</span><button type="button" onClick={() => void load()}>Try Again</button></div></main>
  if (!assignment) return null

  const successState = location.state as { created?: boolean; updated?: boolean } | null
  return <main className="parent-workflow assignment-page" aria-labelledby="assignment-detail-title">
    <header className="parent-workflow__header"><div><p>{assignment.learner_name} · Grade {assignment.grade}</p><h1 id="assignment-detail-title">{assignment.title}</h1><span>Version {assignment.version} · Updated {assignmentDate(assignment.updated_at)}</span></div><div><AssignmentStatusBadge status={assignment.status} /><button type="button" onClick={() => navigate('/parent/assignments')}>All Assignments</button><button type="button" onClick={() => navigate('/parent/dashboard')}>Dashboard</button></div></header>
    {successState?.created ? <div className="assignment-notice assignment-notice--success" role="status">Draft saved. No questions have been generated yet.</div> : null}
    {successState?.updated ? <div className="assignment-notice assignment-notice--success" role="status">Assignment changes saved.</div> : null}
    {error ? <div className="parent-workflow__error" role="alert"><span>{error}</span><button type="button" onClick={() => void load()}>Reload Latest</button></div> : null}

    <div className="assignment-detail__layout">
      <section className="parent-workflow__panel assignment-detail__main">
        <div className="assignment-detail__title-row"><div><p>CBC configuration</p><h2>{assignment.subject} · {assignment.strand}</h2></div>{assignment.is_overdue ? <span className="assignment-flag assignment-flag--danger">Overdue</span> : null}{assignment.is_late_submission ? <span className="assignment-flag">Submitted late</span> : null}</div>
        <dl className="assignment-detail__facts">
          <div><dt>Learner</dt><dd>{assignment.learner_name}</dd></div><div><dt>Grade</dt><dd>Grade {assignment.grade}</dd></div>
          <div><dt>Term</dt><dd>Term {assignment.term}</dd></div><div><dt>Difficulty</dt><dd>{assignment.difficulty}</dd></div>
          <div><dt>Questions</dt><dd>{assignment.question_count}</dd></div><div><dt>Due</dt><dd>{assignmentDate(assignment.due_at)}</dd></div>
          <div><dt>Created</dt><dd>{assignmentDate(assignment.created_at)}</dd></div><div><dt>Published</dt><dd>{assignmentDate(assignment.published_at)}</dd></div>
        </dl>
        <div className="assignment-detail__instructions"><h2>Parent instructions</h2><p>{assignment.instructions || 'No additional instructions were provided.'}</p></div>
      </section>

      <aside className="parent-workflow__panel assignment-detail__actions" aria-labelledby="assignment-actions-title">
        <h2 id="assignment-actions-title">Available actions</h2><p>Actions reflect the latest server lifecycle state.</p>
        {assignment.allowed_actions.includes('edit') ? <button type="button" onClick={() => navigate(`/parent/assignments/${assignment.id}/edit`)}>Edit Assignment</button> : null}
        {assignment.allowed_actions.includes('publish') ? <button type="button" className="assignment-button assignment-button--primary" onClick={() => setPublishDialog(true)}>{knownPublishFailure ? 'Retry Publishing' : 'Publish Assignment'}</button> : null}
        {assignment.allowed_actions.includes('cancel') ? <button type="button" className="assignment-button assignment-button--danger" onClick={() => setCancelDialog(true)}>Cancel Assignment</button> : null}
        {!assignment.allowed_actions.length ? <p className="assignment-detail__read-only">This assignment is read-only.</p> : null}
      </aside>
    </div>

    <section className="parent-workflow__panel assignment-linked" aria-labelledby="linked-assessment-title">
      <div><p>Generated learner activity</p><h2 id="linked-assessment-title">Linked Assessment</h2></div>
      {assignment.linked_assessment ? <div className="assignment-linked__summary"><span className={`assessment-status assessment-status--${assignment.linked_assessment.status}`}>{assignment.linked_assessment.status.replace(/_/g, ' ')}</span><strong>Assessment #{assignment.linked_assessment.assessment_id}</strong>{assignment.linked_assessment.review_path ? <button type="button" onClick={() => navigate(assignment.linked_assessment!.review_path!)}>Open Assessment Review</button> : <small>Review becomes available after learner submission.</small>}</div> : <div className="assignment-linked__empty"><span aria-hidden="true">✨</span><p>Questions will be generated when this draft is published.</p></div>}
    </section>

    <AssignmentDialog open={publishDialog} title="Publish this assignment?" confirmLabel={knownPublishFailure ? 'Start New Publish Attempt' : 'Publish and Generate Questions'} pendingLabel="Generating Questions…" pending={acting} onClose={() => setPublishDialog(false)} onConfirm={() => void publish()}>
      <p>Generate {assignment.question_count} {assignment.difficulty.toLowerCase()} {assignment.subject} questions for <strong>{assignment.learner_name}</strong>?</p><p>This uses the assignment’s current CBC configuration. Generation can take a moment, and this window should stay open.</p>
    </AssignmentDialog>
    <AssignmentDialog open={cancelDialog} title="Cancel this assignment?" confirmLabel="Cancel Assignment" pending={acting} onClose={() => setCancelDialog(false)} onConfirm={() => void cancel()}>
      <p>A cancelled assignment can no longer be opened or submitted by the learner. Generated assessment history and audit records are retained.</p><label className="assignment-dialog__reason">Reason <span>(optional)</span><textarea value={cancelReason} maxLength={240} rows={3} onChange={(event) => setCancelReason(event.target.value)} /></label>
    </AssignmentDialog>
  </main>
}
