import { useEffect, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import type { LearningLesson } from '../api/types'

function lessonError(error: unknown) {
  if (error instanceof ApiError && error.status === 401) return 'Your learner session has expired. Please sign in again.'
  if (error instanceof ApiError && error.status === 404) return 'This learning lesson is unavailable.'
  return 'The lesson could not be loaded. Please try again.'
}

export default function LearningLessonPage() {
  const { assessmentId } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const numericId = Number(assessmentId)
  const [lesson, setLesson] = useState<LearningLesson | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const navigationState = location.state as { learningLibrarySearch?: string } | null
  const libraryPath = `/learner/my-learning${navigationState?.learningLibrarySearch ? `?${navigationState.learningLibrarySearch}` : ''}`

  const load = async () => {
    if (!Number.isInteger(numericId) || numericId < 1) {
      setError('This learning lesson link is invalid.')
      setLoading(false)
      return
    }
    setLoading(true)
    setError('')
    try {
      setLesson(await apiClient.learningLesson(numericId))
    } catch (caught) {
      setError(lessonError(caught))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void load() }, [numericId])

  if (loading) return <div className="learning-lesson__message" role="status">Preparing your learning page…</div>
  if (error) return <div className="learning-lesson__message" role="alert"><p>{error}</p><button type="button" onClick={() => void load()}>Try Again</button></div>
  if (!lesson) return null

  return <main className="learning-lesson" aria-labelledby="learning-lesson-title">
    <header className="learning-lesson__hero">
      <div><p>{lesson.subject} · Grade {lesson.grade} · {lesson.difficulty}</p><h1 id="learning-lesson-title">{lesson.lesson_title}</h1><span className={`learning-mode learning-mode--${lesson.generation_mode}`}>{lesson.generation_mode === 'cbc_aligned' ? 'CBC-aligned source context' : 'General AI Learning'}</span></div>
      <button type="button" onClick={() => navigate(libraryPath)}>Back to My Learning</button>
    </header>
    {lesson.generation_mode === 'general' ? <p className="learning-lesson__notice">This AI-generated lesson is general educational content. It is not presented as officially KICD-approved.</p> : <p className="learning-lesson__notice">This lesson uses source-verified curriculum hierarchy. Any pending specialist approval remains clearly identified in its provenance.</p>}
    <section className="learning-lesson__section"><h2>What you will learn</h2><ul>{lesson.objectives.map((item) => <li key={item}>{item}</li>)}</ul></section>
    <section className="learning-lesson__section"><h2>Concept explanation</h2><p className="learning-lesson__explanation">{lesson.explanation}</p><div className="learning-lesson__concepts">{lesson.key_concepts.map((item) => <span key={item}>{item}</span>)}</div></section>
    <section className="learning-lesson__section"><h2>Worked examples</h2><div className="learning-lesson__examples">{lesson.worked_examples.map((example) => <article key={`${example.title}-${example.problem}`}><h3>{example.title}</h3><p><strong>Problem:</strong> {example.problem}</p><ol>{example.steps.map((step) => <li key={step}>{step}</li>)}</ol><p className="learning-lesson__solution"><strong>Solution:</strong> {example.solution}</p></article>)}</div></section>
    <section className="learning-lesson__practice"><div><h2>Ready to practise?</h2><p>{lesson.questions.length} questions are ready in the existing secure Practice player.</p></div><button type="button" onClick={() => navigate(lesson.practice_path, { state: { fromLearningLibrary: true, learningLibrarySearch: navigationState?.learningLibrarySearch || '' } })}>Open Practice</button></section>
  </main>
}
