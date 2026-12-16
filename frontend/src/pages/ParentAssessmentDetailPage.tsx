import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import type { ParentAssessmentDetail } from '../api/types'
import LoadingIndicator from '../components/ui/LoadingIndicator'

function actionId(prefix: string) {
  return `${prefix}_${crypto.randomUUID().replace(/-/g, '')}`
}

export default function ParentAssessmentDetailPage() {
  const { assessmentId } = useParams()
  const numericId = Number(assessmentId)
  const navigate = useNavigate()
  const [assessment, setAssessment] = useState<ParentAssessmentDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [acting, setActing] = useState<'marking' | 'reviewing' | 'releasing' | null>(null)
  const [questionIndex, setQuestionIndex] = useState(0)
  const [error, setError] = useState('')
  const [retryableError, setRetryableError] = useState(false)

  const load = useCallback(async () => {
    if (!Number.isInteger(numericId) || numericId < 1) return
    setLoading(true)
    setError('')
    setRetryableError(false)
    try { setAssessment(await apiClient.parentAssessment(numericId)) }
    catch (caught) { setError(caught instanceof ApiError && caught.status === 404 ? 'This assessment is not available to your parent account.' : 'Assessment details could not be loaded.') }
    finally { setLoading(false) }
  }, [numericId])

  useEffect(() => { void load() }, [load])
  const answerMap = useMemo(() => new Map(assessment?.answers.map((item) => [item.question_id, item.answer]) || []), [assessment?.answers])

  const act = async (kind: 'marking' | 'reviewing' | 'releasing', operation: () => Promise<unknown>) => {
    setActing(kind)
    setError('')
    setRetryableError(false)
    try { await operation(); await load() }
    catch (caught) {
      const apiError = caught instanceof ApiError ? caught : null
      setError(apiError?.message || 'The action could not be completed. Please retry.')
      setRetryableError(kind === 'marking' && Boolean(apiError && [429, 503].includes(apiError.status)))
      try { setAssessment(await apiClient.parentAssessment(numericId)) } catch { /* Preserve the actionable operation error. */ }
    }
    finally { setActing(null) }
  }

  if (!Number.isInteger(numericId) || numericId < 1) return <main className="parent-workflow"><div role="alert">This assessment link is invalid.</div></main>
  if (loading && !assessment) return <main className="parent-workflow"><p role="status">Loading assessment review…</p></main>
  if (error && !assessment) return <main className="parent-workflow"><div className="parent-workflow__error" role="alert">{error}<button type="button" onClick={() => void load()}>Try Again</button></div></main>
  if (!assessment) return null

  return <main className="parent-workflow parent-review" aria-labelledby="parent-review-title">
    <header className="parent-workflow__header"><div><p>{assessment.learner_name} · Grade {assessment.grade}</p><h1 id="parent-review-title">{assessment.subject} · {assessment.strand}</h1><span>Submitted learner answers are read-only.</span></div><div><span className={`assessment-status assessment-status--${assessment.status}`}>{assessment.status.replace('_', ' ')}</span><button type="button" onClick={() => navigate('/parent/dashboard')}>Dashboard</button><button type="button" onClick={() => navigate('/parent/assessments')}>Back to Assessments</button></div></header>
    {error ? <div className="parent-workflow__error" role="alert"><span>{error}</span>{retryableError ? <span>Retry is safe with a new request after the current action ends.</span> : null}</div> : null}
    {acting ? <LoadingIndicator label={acting === 'marking' ? 'AI is reviewing the answers. This may take a moment.' : acting === 'reviewing' ? 'Saving your parent review…' : 'Releasing feedback to the learner…'} className="parent-review__operation" /> : null}
    <section className="parent-workflow__panel">
      <div className="parent-review__question-nav" aria-label="Assessment question navigation"><strong>Question {questionIndex + 1} of {assessment.questions.length}</strong><div>{assessment.questions.map((question, index) => <button type="button" key={question.id} className={index === questionIndex ? 'is-active' : ''} aria-current={index === questionIndex ? 'step' : undefined} aria-label={`Review question ${index + 1}`} onClick={() => setQuestionIndex(index)}>{index + 1}</button>)}</div></div>
      <div className="parent-review__questions">{assessment.questions.slice(questionIndex, questionIndex + 1).map((question) => {
        const index = questionIndex
        const marked = assessment.result?.marked_questions.find((item) => item.question_id === question.id)
        return <article key={question.id} className="parent-review__question"><span>Question {index + 1} · {question.marks} marks</span><h2>{question.question}</h2><div className="parent-review__answer"><strong>Learner answer</strong><p>{answerMap.get(question.id) || 'Not answered'}</p></div><details><summary>Parent marking guide</summary><p><strong>Expected:</strong> {question.expected_answer}</p><p>{question.marking_guide}</p></details>{marked ? <div className="parent-review__feedback"><strong>{marked.marks_awarded} / {marked.total_marks} marks</strong><p>{marked.feedback}</p></div> : null}</article>
      })}</div>
      <div className="parent-review__question-controls"><button type="button" disabled={questionIndex === 0 || Boolean(acting)} onClick={() => setQuestionIndex((value) => value - 1)}>Previous Question</button><button type="button" disabled={questionIndex === assessment.questions.length - 1 || Boolean(acting)} onClick={() => setQuestionIndex((value) => value + 1)}>Next Question</button></div>
      {assessment.result ? <section className="parent-review__result" aria-labelledby="marking-result-title"><div className="parent-review__ai-warning">AI-assisted marking requires parent judgment. Check every answer before release.</div><h2 id="marking-result-title">Marking Result</h2><strong>{assessment.result.percentage}% · {assessment.result.score} / {assessment.result.total_marks}</strong><p>{assessment.result.overall_feedback}</p></section> : null}
      <div className="parent-review__actions">
        {['submitted', 'marking_failed'].includes(assessment.status) && (!error || retryableError) ? <button type="button" disabled={Boolean(acting)} onClick={() => void act('marking', () => apiClient.markParentAssessment(numericId, actionId('marking')))}>{acting === 'marking' ? <><LoadingIndicator compact label="" /> Marking with AI…</> : assessment.status === 'marking_failed' || retryableError ? 'Retry AI Marking' : 'Start AI Marking'}</button> : null}
        {assessment.status === 'needs_review' ? <button type="button" disabled={Boolean(acting)} onClick={() => void act('reviewing', () => apiClient.reviewParentAssessment(numericId, actionId('review')))}>{acting === 'reviewing' ? <><LoadingIndicator compact label="" /> Saving Review…</> : 'Confirm Parent Review'}</button> : null}
        {assessment.status === 'marked' ? <button type="button" disabled={Boolean(acting)} onClick={() => { if (window.confirm('Release this reviewed result to the learner?')) void act('releasing', () => apiClient.releaseParentAssessment(numericId, actionId('release'))) }}>{acting === 'releasing' ? <><LoadingIndicator compact label="" /> Releasing…</> : 'Release to Learner'}</button> : null}
        {assessment.status === 'released' ? <p className="parent-review__released">✓ Results released to this learner.</p> : null}
      </div>
    </section>
    <section className="parent-workflow__panel parent-audit"><h2>Assessment History</h2><ol>{assessment.audit_events.map((event) => <li key={`${event.event_type}-${event.created_at}`}><strong>{event.event_type.replace(/_/g, ' ')}</strong><span>{event.previous_status || 'new'} → {event.new_status}</span><time>{new Date(event.created_at).toLocaleString()}</time></li>)}</ol></section>
  </main>
}
