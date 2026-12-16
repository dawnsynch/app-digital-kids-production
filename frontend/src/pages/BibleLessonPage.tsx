import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { apiClient } from '../api/client'
import type { BibleLearningLesson, LearnerPracticeAssessment } from '../api/types'
import { bibleLearningError, bibleStatusLabel } from '../bible/bibleLearning'

export default function BibleLessonPage() {
  const { assessmentId } = useParams()
  const navigate = useNavigate()
  const numericId = Number(assessmentId)
  const [lesson, setLesson] = useState<BibleLearningLesson | null>(null)
  const [assessment, setAssessment] = useState<LearnerPracticeAssessment | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async (signal?: AbortSignal) => {
    if (!Number.isInteger(numericId) || numericId < 1) {
      setError('This Bible lesson link is invalid.')
      setLoading(false)
      return
    }
    setLoading(true)
    setError('')
    try {
      const [lessonValue, assessmentValue] = await Promise.all([
        apiClient.bibleLearningLesson(numericId, signal),
        apiClient.learnerPracticeAssessment(numericId),
      ])
      setLesson(lessonValue)
      setAssessment(assessmentValue)
    } catch (caught) {
      if (!(caught instanceof DOMException && caught.name === 'AbortError')) setError(bibleLearningError(caught).message)
    } finally {
      if (!signal?.aborted) setLoading(false)
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    void load(controller.signal)
    return () => controller.abort()
  }, [numericId])

  if (loading) return <div className="bible-state" role="status">Opening your saved Bible lesson…</div>
  if (error) return <div className="bible-state bible-state--error" role="alert"><h2>Lesson unavailable</h2><p>{error}</p><div><button type="button" onClick={() => void load()}>Try Again</button><button type="button" onClick={() => navigate('/learner/bible-learning')}>Back to Bible Learning</button></div></div>
  if (!lesson || !assessment) return null

  const quizLabel = assessment.status === 'ready'
    ? 'Start Bible Quiz'
    : assessment.status === 'released'
      ? 'View Released Feedback'
      : assessment.status === 'submitted' || assessment.status === 'marking' || assessment.status === 'marking_failed' || assessment.status === 'needs_review' || assessment.status === 'marked'
        ? 'View Quiz Submission'
        : 'Open Bible Quiz'

  return <article className="bible-lesson" aria-labelledby="bible-lesson-title">
    <header className="bible-lesson__hero">
      <div><p>{lesson.category}</p><h1 id="bible-lesson-title">{lesson.lesson_title}</h1><span>{lesson.topic} · Grade {lesson.grade} · {lesson.difficulty}</span></div>
      <button type="button" onClick={() => navigate('/learner/bible-learning')}>Back to Bible Learning</button>
    </header>
    <aside className="bible-lesson__notice"><strong>AI-generated paraphrase and explanation</strong><span>This lesson uses references from the curated catalog. It does not display or claim to quote licensed Bible text.</span></aside>
    <section className="bible-lesson__overview"><div><span>Scripture references</span><ul>{lesson.scripture_references.map((reference) => <li key={reference}>{reference}</li>)}</ul></div><div><span>Quiz status</span><strong>{bibleStatusLabel(assessment.status)}</strong></div></section>
    <section className="bible-lesson__section"><p className="bible-lesson__kicker">Learning goals</p><h2>What you will learn</h2><ul>{lesson.objectives.map((objective) => <li key={objective}>{objective}</li>)}</ul></section>
    <section className="bible-lesson__section bible-lesson__reading"><p className="bible-lesson__kicker">AI-generated paraphrase</p><h2>Scripture summary</h2><p>{lesson.scripture_summary}</p><div className="bible-lesson__divider" /><p className="bible-lesson__kicker">AI-generated explanation</p><h2>Explore the lesson</h2><p>{lesson.story_or_explanation}</p></section>
    <div className="bible-lesson__columns"><section className="bible-lesson__section"><p className="bible-lesson__kicker">Character and spiritual learning</p><h2>Lessons to remember</h2><ul>{lesson.spiritual_lessons.map((item) => <li key={item}>{item}</li>)}</ul></section><section className="bible-lesson__section"><p className="bible-lesson__kicker">Everyday application</p><h2>Try this in daily life</h2><ul>{lesson.practical_examples.map((item) => <li key={item}>{item}</li>)}</ul></section></div>
    <section className="bible-lesson__section bible-lesson__reflection"><p className="bible-lesson__kicker">Private reflection — not scored</p><h2>Pause and think</h2><p>Think about these questions on your own or discuss them with a trusted adult. Your reflections are not submitted or marked.</p><ol>{lesson.reflection_questions.map((question) => <li key={question}>{question}</li>)}</ol></section>
    <section className="bible-lesson__quiz"><div><p>Factual comprehension activity</p><h2>Your Bible quiz is ready</h2><span>{lesson.questions.length} learner-safe text questions use the existing secure Practice player. Personal reflections are not part of the quiz.</span></div><button type="button" onClick={() => navigate(lesson.quiz_path, { state: { fromBibleLearning: true, bibleLessonPath: `/learner/bible/${lesson.assessment_id}` } })}>{quizLabel}</button></section>
  </article>
}
