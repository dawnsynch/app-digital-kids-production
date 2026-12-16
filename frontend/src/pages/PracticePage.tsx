import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import { ArrowRightIcon, CalendarIcon, GradeIcon, MathGridIcon, PieIcon, ShieldCheckIcon } from '../components/icons/Icons'
import DifficultyPicker from '../components/practice/DifficultyPicker'
import KitoTipCard from '../components/practice/KitoTipCard'
import PracticeHeader from '../components/practice/PracticeHeader'
import QuestionCountPicker from '../components/practice/QuestionCountPicker'
import SetupFieldRow from '../components/practice/SetupFieldRow'
import StepIndicator from '../components/practice/StepIndicator'
import { useUI } from '../components/ui/UIContext'
import LoadingIndicator from '../components/ui/LoadingIndicator'
import { SETUP_FIELDS, type SetupField } from '../data/practiceContent'
import { usePractice } from '../practice/PracticeContext'
import { ApiError, apiClient } from '../api/client'
import type { LearnerAssessmentListItem, LearningGenerationMode } from '../api/types'
import { resolvePracticeSubject } from '../subjects/subjectMapping'

export default function PracticePage() {
  const { notify } = useUI()
  const { user } = useAuth()
  const learnerMode = user?.role === 'learner'
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const { options, loading, error, loadOptions, generate } = usePractice()
  const [step, setStep] = useState(0)
  const [values, setValues] = useState<Record<string, string>>(() => Object.fromEntries(SETUP_FIELDS.map((field) => [field.id, field.defaultValue])))
  const [difficulty, setDifficulty] = useState('medium')
  const [questions, setQuestions] = useState(10)
  const [recent, setRecent] = useState<LearnerAssessmentListItem[]>([])
  const [selectionError, setSelectionError] = useState<string | null>(null)
  const [generationMode, setGenerationMode] = useState<LearningGenerationMode>('general')
  const [topic, setTopic] = useState('Fractions')
  const [learningObjective, setLearningObjective] = useState('')
  const [subStrandId, setSubStrandId] = useState('')
  const [learningLoading, setLearningLoading] = useState(false)
  const [learningError, setLearningError] = useState('')
  const topicEdited = useRef(false)
  const requestedSubjectId = searchParams.get('subjectId')
  const requestedSubject = searchParams.get('subject')
  const requestedStrand = searchParams.get('strand')

  useEffect(() => {
    if (!learnerMode || options) return
    void loadOptions().catch(() => undefined)
  }, [learnerMode, options, loadOptions])

  useEffect(() => {
    if (!learnerMode) return
    let active = true
    void apiClient.learnerAssessments().then((items) => { if (active) setRecent(items) }).catch(() => undefined)
    return () => { active = false }
  }, [learnerMode])

  useEffect(() => {
    if (!options) return
    const resolution = resolvePracticeSubject(requestedSubjectId, requestedSubject, options.subjects.map((item) => item.name))
    const subject = resolution.subject
    setSelectionError(resolution.error)
    const subjectOptions = options.subjects.find((item) => item.name === subject)?.strands || []
    const strand = subjectOptions.includes(requestedStrand || '') ? requestedStrand! : subjectOptions[0] || ''
    setValues({ grade: `Grade ${options.grade}`, term: `Term ${options.terms[0]}`, subject, strand })
    const selected = options.subjects.find((item) => item.name === subject)
    const selectedStrand = selected?.strand_options.find((item) => item.name === strand)
    setSubStrandId(selectedStrand?.sub_strands[0]?.id || '')
    if (!topicEdited.current) setTopic(requestedStrand || strand || 'Fractions')
    setQuestions(options.question_counts.includes(10) ? 10 : options.question_counts[0])
  }, [options, requestedStrand, requestedSubject, requestedSubjectId])

  const fields = useMemo<SetupField[]>(() => {
    if (!options) return SETUP_FIELDS
    const selectedSubject = options.subjects.find((item) => item.name === values.subject) || options.subjects[0]
    return [
      { id: 'grade', step: 1, label: 'Your verified grade', icon: GradeIcon, defaultValue: `Grade ${options.grade}`, options: [`Grade ${options.grade}`] },
      { id: 'term', step: 2, label: 'Choose your term', icon: CalendarIcon, defaultValue: `Term ${options.terms[0]}`, options: options.terms.map((item) => `Term ${item}`) },
      { id: 'subject', step: 3, label: 'Choose your subject', icon: MathGridIcon, defaultValue: options.subjects[0]?.name || '', options: options.subjects.map((item) => item.name) },
      { id: 'strand', step: 4, label: 'Choose your strand', icon: PieIcon, defaultValue: selectedSubject?.strands[0] || '', options: selectedSubject?.strands || [] },
    ]
  }, [options, values.subject])

  const updateValue = (fieldId: string, value: string) => {
    setValues((current) => {
      if (!options) return { ...current, [fieldId]: value }
      if (fieldId === 'strand') {
        const subject = options.subjects.find((item) => item.name === current.subject)
        const strand = subject?.strand_options.find((item) => item.name === value)
        setSubStrandId(strand?.sub_strands[0]?.id || '')
        return { ...current, strand: value }
      }
      if (fieldId !== 'subject') return { ...current, [fieldId]: value }
      const strand = options.subjects.find((item) => item.name === value)?.strands[0] || ''
      const subject = options.subjects.find((item) => item.name === value)
      const strandOption = subject?.strand_options.find((item) => item.name === strand)
      setSubStrandId(strandOption?.sub_strands[0]?.id || '')
      return { ...current, subject: value, strand }
    })
  }

  const selectedSubjectOption = options?.subjects.find((item) => item.name === values.subject)
  const selectedStrandOption = selectedSubjectOption?.strand_options.find((item) => item.name === values.strand)
  const selectedSubStrand = selectedStrandOption?.sub_strands.find((item) => item.id === subStrandId)
  const cbcAvailable = Boolean(selectedStrandOption?.verification_status === 'source_verified' && selectedStrandOption.sub_strands.length)
  const aiLearningAvailable = selectedSubjectOption?.id !== 'christian-religious-education'

  const selectStep = (index: number) => {
    if (learnerMode) return
    setStep(index)
    if (index > 0) notify(index === 1 ? 'Review comes once your quiz is set up.' : 'The practice quiz is not available in this preview.')
  }

  const startPractice = async () => {
    if (!learnerMode || !options) {
      const summary = [values.grade, values.term, values.subject, values.strand].join(' · ')
      notify(`Sign in as a learner to begin — your preview setup is ready: ${summary}, ${questions} questions.`)
      return
    }
    const term = Number(values.term.replace('Term ', '')) as 1 | 2 | 3
    if (!values.subject || !values.strand || !options.question_counts.includes(questions)) {
      notify('Choose a valid subject, strand and question count.')
      return
    }
    try {
      const assessment = await generate({ term, subject: values.subject, strand: values.strand, difficulty: difficulty === 'easy' ? 'Easy' : difficulty === 'challenge' ? 'Hard' : 'Medium', question_count: questions })
      setStep(2)
      navigate(`/learner/practice/${assessment.assessment_id}`)
    } catch {
      // Safe error copy is rendered from the practice context.
    }
  }

  const startLearning = async () => {
    if (!learnerMode || !options || !selectedSubjectOption) {
      notify('Sign in as a learner to generate a lesson.')
      return
    }
    if (!aiLearningAvailable) {
      setLearningError('This subject is not available in the AI learning milestone. Existing Practice remains available.')
      return
    }
    if (generationMode === 'cbc_aligned' && (!selectedStrandOption || !selectedSubStrand)) {
      setLearningError('This subject does not have a verified CBC topic here. Choose General AI Learning instead.')
      return
    }
    const normalizedTopic = generationMode === 'cbc_aligned' ? selectedSubStrand!.name : topic.trim()
    if (normalizedTopic.length < 2) {
      setLearningError('Enter an educational topic with at least 2 characters.')
      return
    }
    setLearningLoading(true)
    setLearningError('')
    try {
      const term = Number(values.term.replace('Term ', '')) as 1 | 2 | 3
      const lesson = await apiClient.generateLearningLesson({
        request_id: crypto.randomUUID().replace(/-/g, ''), generation_mode: generationMode, term,
        subject_id: selectedSubjectOption.id, topic: normalizedTopic,
        difficulty: difficulty === 'easy' ? 'Easy' : difficulty === 'challenge' ? 'Hard' : 'Medium',
        question_count: questions, learning_objective: learningObjective.trim() || null,
        strand_id: generationMode === 'cbc_aligned' ? selectedStrandOption?.id : null,
        sub_strand_id: generationMode === 'cbc_aligned' ? selectedSubStrand?.id : null,
        objective_id: generationMode === 'cbc_aligned' ? selectedSubStrand?.objectives[0]?.id || null : null,
        language: selectedSubjectOption.id === 'kiswahili' ? 'Kiswahili' : 'English',
      })
      navigate(`/learner/learn/${lesson.assessment_id}`)
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 429) setLearningError('You have reached the learning generation limit. Please try again later.')
      else if (caught instanceof ApiError && caught.status === 401) setLearningError('Your learner session has expired. Please sign in again.')
      else if (caught instanceof ApiError && caught.status < 500) setLearningError(caught.message)
      else setLearningError('Learning content could not be prepared safely. Please try again.')
    } finally {
      setLearningLoading(false)
    }
  }

  return <div className="practice">
    <PracticeHeader />
    {learnerMode && options && <div className="practice__learner-context" role="status"><strong>{options.learner_name}</strong> · Grade {options.grade} verified learner practice</div>}
    <StepIndicator active={step} onSelect={selectStep} />
    {(error || selectionError || learningError) && <div className="practice__error" role="alert">{error || selectionError || learningError}</div>}
    {learnerMode ? <section className="learning-setup" aria-labelledby="learning-mode-title">
      <div><p className="learning-setup__eyebrow">AI-powered learning</p><h2 id="learning-mode-title">Choose how this lesson should be prepared</h2></div>
      <div className="learning-setup__modes" role="radiogroup" aria-label="Learning mode">
        <button type="button" role="radio" aria-checked={generationMode === 'general'} className={generationMode === 'general' ? 'is-active' : ''} onClick={() => { setGenerationMode('general'); setLearningError('') }}><strong>General AI Learning</strong><span>Learn a safe, bounded topic without an official curriculum claim.</span></button>
        <button type="button" role="radio" aria-checked={generationMode === 'cbc_aligned'} className={generationMode === 'cbc_aligned' ? 'is-active' : ''} onClick={() => { setGenerationMode('cbc_aligned'); setLearningError('') }}><strong>CBC-Aligned Learning</strong><span>Use available source-verified curriculum hierarchy and provenance.</span></button>
      </div>
      {generationMode === 'general' ? <div className="learning-setup__inputs"><label>Educational topic<input value={topic} maxLength={120} onChange={(event) => { topicEdited.current = true; setTopic(event.target.value) }} placeholder="For example: Equivalent fractions" /></label><label>Learning goal <span>(optional)</span><input value={learningObjective} maxLength={240} onChange={(event) => setLearningObjective(event.target.value)} placeholder="What would you like to understand?" /></label></div> : <div className="learning-setup__inputs"><label>Verified sub-strand<select value={subStrandId} onChange={(event) => setSubStrandId(event.target.value)} disabled={!cbcAvailable}><option value="">Select a verified topic</option>{selectedStrandOption?.sub_strands.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>{!cbcAvailable ? <p className="learning-setup__limitation">No verified CBC mapping is available for this selection. General AI Learning remains available.</p> : <p className="learning-setup__provenance">Source provenance will be attached. Pending specialist approval is not presented as official approval.</p>}</div>}
    </section> : null}
    <div className="practice__grid" aria-busy={loading}>
      <section className="practice__setup">{fields.map((field) => <SetupFieldRow key={field.id} field={field} value={values[field.id] || field.defaultValue} onChange={(value) => updateValue(field.id, value)} />)}</section>
      <div className="practice__column"><DifficultyPicker value={difficulty} onChange={setDifficulty} /><QuestionCountPicker value={questions} onChange={setQuestions} options={options?.question_counts} /></div>
    </div>
    <div className="practice__actions"><KitoTipCard strand={values.strand} /><div className="practice__cta">
      {learnerMode ? <button type="button" className="practice__start" onClick={() => void startLearning()} disabled={learningLoading || loading || Boolean(selectionError) || !options || !aiLearningAvailable}>{learningLoading ? <><LoadingIndicator compact label="" /> Creating Your Lesson…</> : <>Learn This Topic <ArrowRightIcon size={19} /></>}</button> : null}
      <button type="button" className="practice__start practice__start--secondary" onClick={() => void startPractice()} disabled={loading || learningLoading || Boolean(selectionError) || (learnerMode && !options)}>{loading ? <><LoadingIndicator compact label="" /> Preparing Questions…</> : <>Start Practice Now <ArrowRightIcon size={19} /></>}</button>
      <p className="practice__note"><ShieldCheckIcon size={17} />Questions are private to your learner session.</p>
    </div></div>
    {learnerMode && recent.length > 0 ? <section className="practice-recent" aria-labelledby="recent-practice-title"><h2 id="recent-practice-title">Recent Practice</h2><div>{recent.map((item) => <button type="button" key={item.assessment_id} onClick={() => navigate(`/learner/practice/${item.assessment_id}`)}><span><strong>{item.subject}</strong> · {item.strand}</span><em className={`assessment-status assessment-status--${item.status}`}>{item.status.replace('_', ' ')}</em></button>)}</div></section> : null}
  </div>
}
