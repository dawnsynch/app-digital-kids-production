import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { apiClient } from '../api/client'
import type { LearningLibraryItem, LearningLibraryStatus } from '../api/types'
import {
  LEARNING_LIBRARY_STATUSES,
  learningLibraryActionLabel,
  learningLibraryDate,
  learningLibraryError,
  learningLibraryStatusLabel,
} from '../learning/learningLibrary'

const PAGE_SIZE = 8

export default function LearningLibraryPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [items, setItems] = useState<LearningLibraryItem[]>([])
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [subject, setSubject] = useState(searchParams.get('subject') || '')
  const [topic, setTopic] = useState(searchParams.get('topic') || '')
  const [status, setStatus] = useState(searchParams.get('status') || '')
  const [order, setOrder] = useState<'newest' | 'oldest'>(searchParams.get('order') === 'oldest' ? 'oldest' : 'newest')
  const [subjects, setSubjects] = useState<string[]>([])
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const requestSequence = useRef(0)
  const navigate = useNavigate()

  useEffect(() => {
    let active = true
    void apiClient.learnerPracticeOptions().then((options) => {
      if (active) setSubjects(options.subjects.map((item) => item.name))
    }).catch(() => undefined)
    return () => { active = false }
  }, [])

  const load = useCallback(async (cursor?: string, signal?: AbortSignal) => {
    const sequence = ++requestSequence.current
    cursor ? setLoadingMore(true) : setLoading(true)
    setError('')
    try {
      const page = await apiClient.learningLibrary({
        subject: subject || undefined,
        topic: topic.trim().length >= 2 ? topic.trim() : undefined,
        status: status ? status as LearningLibraryStatus : undefined,
        order,
        cursor,
        limit: PAGE_SIZE,
      }, signal)
      if (sequence !== requestSequence.current) return
      setItems((current) => {
        if (!cursor) return page.items
        const byId = new Map(current.map((item) => [item.assessment_id, item]))
        page.items.forEach((item) => byId.set(item.assessment_id, item))
        return [...byId.values()]
      })
      setNextCursor(page.next_cursor)
    } catch (caught) {
      if (sequence === requestSequence.current && !(caught instanceof DOMException && caught.name === 'AbortError')) {
        setError(learningLibraryError(caught))
      }
    } finally {
      if (sequence === requestSequence.current) {
        setLoading(false)
        setLoadingMore(false)
      }
    }
  }, [order, status, subject, topic])

  useEffect(() => {
    const params = new URLSearchParams()
    if (subject) params.set('subject', subject)
    if (topic.trim()) params.set('topic', topic.trim())
    if (status) params.set('status', status)
    if (order === 'oldest') params.set('order', order)
    setSearchParams(params, { replace: true })
    const controller = new AbortController()
    void load(undefined, controller.signal)
    return () => controller.abort()
  }, [load, order, setSearchParams, status, subject, topic])

  const librarySearch = searchParams.toString()
  const openLesson = (item: LearningLibraryItem) => {
    navigate(item.lesson_path, { state: { learningLibrarySearch: librarySearch } })
  }
  const openPractice = (item: LearningLibraryItem) => {
    navigate(item.practice_path, { state: { fromLearningLibrary: true, learningLibrarySearch: librarySearch } })
  }
  const clearFilters = () => {
    setSubject('')
    setTopic('')
    setStatus('')
    setOrder('newest')
  }

  return <section className="learning-library" aria-labelledby="learning-library-title">
    <header className="learning-library__hero">
      <div><p>Your saved AI lessons</p><h1 id="learning-library-title">My Learning</h1><span>Reopen a lesson or continue its existing Practice activity without generating it again.</span></div>
      <button type="button" onClick={() => navigate('/learner/practice')}>Generate New Lesson</button>
    </header>

    <section className="learner-panel learning-library__directory">
      <div className="learning-library__filters" aria-label="Learning library filters">
        <label>Subject<select value={subject} onChange={(event) => setSubject(event.target.value)}><option value="">All subjects</option>{subjects.map((item) => <option key={item} value={item}>{item}</option>)}</select></label>
        <label>Topic<input value={topic} maxLength={120} placeholder="Search saved topics" onChange={(event) => setTopic(event.target.value)} /></label>
        <label>Status<select value={status} onChange={(event) => setStatus(event.target.value)}><option value="">All statuses</option>{LEARNING_LIBRARY_STATUSES.map((item) => <option key={item} value={item}>{learningLibraryStatusLabel(item)}</option>)}</select></label>
        <label>Order<select value={order} onChange={(event) => setOrder(event.target.value as 'newest' | 'oldest')}><option value="newest">Newest first</option><option value="oldest">Oldest first</option></select></label>
        <button type="button" className="learning-library__clear" onClick={clearFilters} disabled={!subject && !topic && !status && order === 'newest'}>Clear Filters</button>
      </div>

      {loading ? <div className="learning-library__skeleton" role="status" aria-label="Loading saved lessons"><span /><span /><span /></div> : null}
      {error ? <div className="learning-library__state learning-library__state--error" role="alert"><h2>We could not load My Learning</h2><p>{error}</p><button type="button" onClick={() => void load()}>Try Again</button></div> : null}
      {!loading && !error && items.length === 0 ? <div className="learning-library__state"><span aria-hidden="true">📖</span><h2>{subject || topic || status ? 'No saved lessons match these filters' : 'Your learning library is ready'}</h2><p>{subject || topic || status ? 'Try clearing one or more filters.' : 'Generate your first AI lesson and it will appear here for you to revisit.'}</p><button type="button" onClick={subject || topic || status ? clearFilters : () => navigate('/learner/practice')}>{subject || topic || status ? 'Clear Filters' : 'Generate First Lesson'}</button></div> : null}

      {!loading && !error && items.length > 0 ? <div className="learning-library__list">{items.map((item) => {
        const primaryAction = item.allowed_actions.find((action) => action !== 'open_lesson')
        return <article className="learning-library-card" key={item.assessment_id}>
          <div className="learning-library-card__top"><span className={`learning-library-status learning-library-status--${item.assessment_status}`}>{learningLibraryStatusLabel(item.assessment_status)}</span><span>{item.generation_mode === 'cbc_aligned' ? 'CBC-aligned context' : 'General AI Learning'}</span></div>
          <h2>{item.lesson_title}</h2><p>{item.subject} · {item.topic}</p>
          <dl><div><dt>Grade</dt><dd>{item.grade}</dd></div><div><dt>Difficulty</dt><dd>{item.difficulty}</dd></div><div><dt>Created</dt><dd>{learningLibraryDate(item.created_at)}</dd></div></dl>
          <div className="learning-library-card__actions"><button type="button" onClick={() => openLesson(item)}>Open Lesson</button>{primaryAction ? <button type="button" className="is-primary" onClick={() => openPractice(item)}>{learningLibraryActionLabel(primaryAction)}</button> : null}</div>
        </article>
      })}</div> : null}
      {nextCursor && !error ? <button type="button" className="learning-library__more" disabled={loadingMore} onClick={() => void load(nextCursor)}>{loadingMore ? 'Loading…' : 'Load More Lessons'}</button> : null}
    </section>
  </section>
}
