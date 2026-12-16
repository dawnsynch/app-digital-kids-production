import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import type { AssignmentDetail, AssignmentDifficulty, AssignmentOptions, Student } from '../api/types'
import { assignmentError, assignmentRequestId, editableFields, utcToLocalInput } from '../assignments/assignment'
import AssignmentStatusBadge from '../components/parent-assignments/AssignmentStatusBadge'

type FormState = {
  studentId: string
  title: string
  term: string
  subject: string
  strand: string
  difficulty: AssignmentDifficulty | ''
  questionCount: string
  instructions: string
  dueLocal: string
}

const EMPTY_FORM: FormState = { studentId: '', title: '', term: '', subject: '', strand: '', difficulty: '', questionCount: '', instructions: '', dueLocal: '' }

export default function ParentAssignmentFormPage() {
  const { assignmentId } = useParams()
  const numericId = assignmentId ? Number(assignmentId) : null
  const editing = numericId !== null
  const navigate = useNavigate()
  const [learners, setLearners] = useState<Student[]>([])
  const [assignment, setAssignment] = useState<AssignmentDetail | null>(null)
  const [options, setOptions] = useState<AssignmentOptions | null>(null)
  const [form, setForm] = useState<FormState>(EMPTY_FORM)
  const [loading, setLoading] = useState(true)
  const [optionsLoading, setOptionsLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [fieldError, setFieldError] = useState('')
  const [conflict, setConflict] = useState(false)
  const createRequestId = useRef(assignmentRequestId('create'))
  const optionSequence = useRef(0)
  const loadSequence = useRef(0)

  const applyAssignment = useCallback((value: AssignmentDetail, displayTimezone: string) => {
    setAssignment(value)
    setForm({
      studentId: String(value.student_id), title: value.title, term: String(value.term), subject: value.subject,
      strand: value.strand, difficulty: value.difficulty, questionCount: String(value.question_count),
      instructions: value.instructions || '', dueLocal: utcToLocalInput(value.due_at, displayTimezone),
    })
  }, [])

  const loadOptions = useCallback(async (studentId: number, preserveValues = false) => {
    const sequence = ++optionSequence.current
    setOptionsLoading(true)
    try {
      const value = await apiClient.parentAssignmentOptions(studentId)
      if (sequence !== optionSequence.current) return
      setOptions(value)
      if (!preserveValues) setForm((current) => ({ ...current, term: String(value.terms[0] || ''), subject: '', strand: '', difficulty: value.difficulties[0] || '', questionCount: String(value.question_counts[0] || '') }))
      return value
    } catch (caught) {
      if (sequence === optionSequence.current) setError(assignmentError(caught, 'CBC assignment options could not be loaded.'))
    } finally {
      if (sequence === optionSequence.current) setOptionsLoading(false)
    }
  }, [])

  const load = useCallback(async () => {
    const sequence = ++loadSequence.current
    if (editing && (!Number.isInteger(numericId) || Number(numericId) < 1)) { setError('This assignment link is invalid.'); setLoading(false); return }
    setLoading(true); setError(''); setConflict(false)
    try {
      if (editing) {
        const [studentList, detail] = await Promise.all([apiClient.listStudents(), apiClient.parentAssignment(Number(numericId))])
        const optionValue = await loadOptions(detail.student_id, true)
        if (sequence !== loadSequence.current) return
        setLearners(studentList)
        applyAssignment(detail, optionValue?.display_timezone || 'Africa/Nairobi')
      } else {
        const studentList = await apiClient.listStudents()
        if (sequence !== loadSequence.current) return
        setLearners(studentList)
        if (studentList.length) {
          setForm((current) => ({ ...current, studentId: String(studentList[0].id) }))
          await loadOptions(studentList[0].id)
        }
      }
    } catch (caught) { if (sequence === loadSequence.current) setError(assignmentError(caught, editing ? 'Assignment details could not be loaded.' : 'Learners could not be loaded.')) }
    finally { if (sequence === loadSequence.current) setLoading(false) }
  }, [applyAssignment, editing, loadOptions, numericId])

  useEffect(() => { void load() }, [load])
  const fields = assignment ? editableFields(assignment) : { configuration: true, title: true, instructions: true, due: true }
  const selectedSubject = options?.subjects.find((item) => item.name === form.subject)
  const readOnly = editing && !assignment?.allowed_actions.includes('edit')
  const heading = editing ? 'Edit Assignment' : 'Create Assignment'

  const update = (name: keyof FormState, value: string) => setForm((current) => ({ ...current, [name]: value }))
  const selectLearner = async (value: string) => {
    setForm((current) => ({ ...current, studentId: value, subject: '', strand: '' }))
    setOptions(null); setError('')
    if (value) await loadOptions(Number(value))
  }
  const selectSubject = (value: string) => setForm((current) => ({ ...current, subject: value, strand: '' }))

  const validate = () => {
    if (!form.studentId) return 'Choose a learner.'
    if (fields.title && !form.title.trim()) return 'Enter an assignment title.'
    if (fields.configuration && (!form.term || !form.subject || !form.strand || !form.difficulty || !form.questionCount)) return 'Choose every CBC configuration field.'
    if (form.title.length > 160) return 'Keep the title to 160 characters or fewer.'
    if (form.instructions.length > 2000) return 'Keep instructions to 2,000 characters or fewer.'
    return ''
  }

  const save = async () => {
    const validation = validate(); setFieldError(validation)
    if (validation || saving || readOnly) return
    setSaving(true); setError(''); setConflict(false)
    try {
      if (!editing) {
        const created = await apiClient.createParentAssignment({
          request_id: createRequestId.current,
          student_id: Number(form.studentId), term: Number(form.term) as 1 | 2 | 3,
          subject: form.subject, strand: form.strand, difficulty: form.difficulty as AssignmentDifficulty,
          question_count: Number(form.questionCount), title: form.title.trim(), instructions: form.instructions.trim() || null,
          ...(form.dueLocal && options ? { due_local: form.dueLocal, due_timezone: options.display_timezone } : {}),
        })
        navigate(`/parent/assignments/${created.id}`, { replace: true, state: { created: true } })
      } else if (assignment) {
        const payload: Parameters<typeof apiClient.updateParentAssignment>[1] = { expected_version: assignment.version }
        if (fields.configuration) Object.assign(payload, {
          student_id: Number(form.studentId), term: Number(form.term) as 1 | 2 | 3, subject: form.subject,
          strand: form.strand, difficulty: form.difficulty as AssignmentDifficulty, question_count: Number(form.questionCount),
        })
        if (fields.title) payload.title = form.title.trim()
        if (fields.instructions) payload.instructions = form.instructions.trim() || null
        const originalDueLocal = options ? utcToLocalInput(assignment.due_at, options.display_timezone) : ''
        if (fields.due && options && form.dueLocal !== originalDueLocal) {
          if (form.dueLocal) Object.assign(payload, { due_local: form.dueLocal, due_timezone: options.display_timezone })
          else if (assignment.due_at && assignment.status !== 'started') payload.clear_due_date = true
        }
        const updated = await apiClient.updateParentAssignment(assignment.id, payload)
        navigate(`/parent/assignments/${updated.id}`, { replace: true, state: { updated: true } })
      }
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 409) setConflict(true)
      setError(assignmentError(caught, 'The assignment could not be saved. Please retry.'))
    } finally { setSaving(false) }
  }

  if (loading) return <main className="parent-workflow assignment-page"><p role="status">Loading assignment form…</p></main>

  return <main className="parent-workflow assignment-page" aria-labelledby="assignment-form-title">
    <header className="parent-workflow__header"><div><p>{editing ? 'Version-aware assignment editing' : 'New CBC activity draft'}</p><h1 id="assignment-form-title">{heading}</h1><span>{assignment ? `${assignment.learner_name} · version ${assignment.version}` : 'Saving a draft does not generate questions.'}</span></div><div>{assignment ? <AssignmentStatusBadge status={assignment.status} /> : null}<button type="button" onClick={() => navigate(editing && numericId ? `/parent/assignments/${numericId}` : '/parent/assignments')}>Cancel</button></div></header>
    {error ? <div className="parent-workflow__error" role="alert"><span>{error}</span>{conflict ? <button type="button" onClick={() => void load()}>Reload Latest</button> : null}</div> : null}
    {readOnly ? <section className="parent-workflow__panel parent-workflow__empty"><span aria-hidden="true">🔒</span><h2>This assignment is read-only</h2><p>Its current lifecycle state no longer allows edits.</p><button type="button" onClick={() => navigate(`/parent/assignments/${numericId}`)}>View Assignment</button></section> : null}
    {!readOnly ? <section className="parent-workflow__panel assignment-form">
      {learners.length === 0 ? <div className="parent-workflow__empty"><span aria-hidden="true">🌱</span><h2>Add a learner first</h2><p>Assignments can only be created for a learner owned by this parent account.</p><button type="button" onClick={() => navigate('/parent/select-learner')}>Manage Learners</button></div> : <>
        <div className="assignment-form__grid">
          <label className="assignment-form__wide">Assignment title<input value={form.title} maxLength={160} disabled={!fields.title} onChange={(event) => update('title', event.target.value)} /><small>{fields.title ? 'A clear title helps your learner recognise the activity.' : 'The title cannot be changed in this state.'}</small></label>
          <label>Learner<select value={form.studentId} disabled={!fields.configuration || optionsLoading} onChange={(event) => void selectLearner(event.target.value)}>{learners.map((learner) => <option key={learner.id} value={learner.id}>{learner.name}</option>)}</select></label>
          <div className="assignment-form__derived"><span>Stored CBC grade</span><strong>{options ? `Grade ${options.grade}` : 'Loading…'}</strong><small>Grade comes from the learner profile.</small></div>
          <label>School term<select value={form.term} disabled={!fields.configuration || optionsLoading} onChange={(event) => update('term', event.target.value)}>{options?.terms.map((term) => <option key={term} value={term}>Term {term}</option>)}</select></label>
          <label>Subject<select value={form.subject} disabled={!fields.configuration || optionsLoading} onChange={(event) => selectSubject(event.target.value)}><option value="">Choose subject</option>{options?.subjects.map((subject) => <option key={subject.name} value={subject.name}>{subject.name}</option>)}</select></label>
          <label>Topic / strand<select value={form.strand} disabled={!fields.configuration || !form.subject || optionsLoading} onChange={(event) => update('strand', event.target.value)}><option value="">Choose topic</option>{selectedSubject?.strands.map((strand) => <option key={strand} value={strand}>{strand}</option>)}</select></label>
          <label>Difficulty<select value={form.difficulty} disabled={!fields.configuration || optionsLoading} onChange={(event) => update('difficulty', event.target.value)}>{options?.difficulties.map((difficulty) => <option key={difficulty} value={difficulty}>{difficulty}</option>)}</select></label>
          <label>Question count<select value={form.questionCount} disabled={!fields.configuration || optionsLoading} onChange={(event) => update('questionCount', event.target.value)}>{options?.question_counts.map((count) => <option key={count} value={count}>{count} questions</option>)}</select></label>
          <label>Due date and time <span className="assignment-form__optional">Optional</span><input type="datetime-local" value={form.dueLocal} disabled={!fields.due} onChange={(event) => update('dueLocal', event.target.value)} /><small>{options ? `Shown in ${options.display_timezone}.` : 'Loading timezone…'}{assignment?.status === 'started' ? ' Started assignments may only be extended.' : ''}</small></label>
          <label className="assignment-form__wide">Instructions <span className="assignment-form__optional">Optional</span><textarea rows={5} value={form.instructions} maxLength={2000} disabled={!fields.instructions} onChange={(event) => update('instructions', event.target.value)} /><small>{form.instructions.length} / 2,000 characters</small></label>
        </div>
        {fieldError ? <p className="assignment-form__validation" role="alert">{fieldError}</p> : null}
        <div className="assignment-form__actions"><button type="button" onClick={() => navigate(editing && numericId ? `/parent/assignments/${numericId}` : '/parent/assignments')}>Discard</button><button type="button" className="assignment-button assignment-button--primary" disabled={saving || optionsLoading} onClick={() => void save()}>{saving ? 'Saving…' : editing ? 'Save Changes' : 'Save Draft'}</button></div>
      </>}
    </section> : null}
  </main>
}
