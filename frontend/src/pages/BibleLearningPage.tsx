import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiClient } from '../api/client'
import type { BibleLearningCategory, BibleLearningLibraryItem, BibleLearningOptions, BibleLearningTopic, LearningLibraryStatus } from '../api/types'
import { bibleLearningError, type BibleGenerationState } from '../bible/bibleLearning'
import BibleCategoryCard from '../components/bible-learning/BibleCategoryCard'
import BibleHeroSection from '../components/bible-learning/BibleHeroSection'
import BibleLearningHistory from '../components/bible-learning/BibleLearningHistory'
import BiblePracticeCard from '../components/bible-learning/BiblePracticeCard'
import BibleProgressCard from '../components/bible-learning/BibleProgressCard'
import BibleRecommendedCard from '../components/bible-learning/BibleRecommendedCard'
import ContinueBibleCard from '../components/bible-learning/ContinueBibleCard'
import VerseOfTheDay from '../components/bible-learning/VerseOfTheDay'
import LoadingIndicator from '../components/ui/LoadingIndicator'

const PAGE_SIZE = 8

function requestId() {
  return `bible_${crypto.randomUUID().replace(/-/g, '')}`
}

export default function BibleLearningPage() {
  const navigate = useNavigate()
  const [options, setOptions] = useState<BibleLearningOptions | null>(null)
  const [selectedCategoryId, setSelectedCategoryId] = useState('')
  const [difficulty, setDifficulty] = useState<'Easy' | 'Medium' | 'Hard'>('Medium')
  const [items, setItems] = useState<BibleLearningLibraryItem[]>([])
  const [recentItem, setRecentItem] = useState<BibleLearningLibraryItem | undefined>()
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [historyStatus, setHistoryStatus] = useState<'' | LearningLibraryStatus>('')
  const [loading, setLoading] = useState(true)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [historyError, setHistoryError] = useState('')
  const [generationState, setGenerationState] = useState<BibleGenerationState>('ready')
  const [generationError, setGenerationError] = useState('')
  const [generatingTopicId, setGeneratingTopicId] = useState('')
  const generationRequest = useRef<{ signature: string; id: string } | null>(null)
  const historySequence = useRef(0)
  const topicPanelRef = useRef<HTMLElement>(null)
  const topicHeadingRef = useRef<HTMLHeadingElement>(null)
  const pendingTopicFocus = useRef(false)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError('')
    void apiClient.bibleLearningOptions(controller.signal).then(setOptions).catch((caught) => {
      if (!(caught instanceof DOMException && caught.name === 'AbortError')) setError(bibleLearningError(caught).message)
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [])

  const loadHistory = useCallback(async (cursor?: string, signal?: AbortSignal) => {
    const sequence = ++historySequence.current
    cursor ? setLoadingMore(true) : setHistoryLoading(true)
    setHistoryError('')
    try {
      const page = await apiClient.bibleLearningLibrary({ status: historyStatus || undefined, cursor, limit: PAGE_SIZE }, signal)
      if (sequence !== historySequence.current) return
      setItems((current) => {
        if (!cursor) return page.items
        const unique = new Map(current.map((item) => [item.assessment_id, item]))
        page.items.forEach((item) => unique.set(item.assessment_id, item))
        return [...unique.values()]
      })
      if (!historyStatus && !cursor) setRecentItem(page.items[0])
      setNextCursor(page.next_cursor)
    } catch (caught) {
      if (sequence !== historySequence.current || (caught instanceof DOMException && caught.name === 'AbortError')) return
      setHistoryError(bibleLearningError(caught).message)
    } finally {
      if (sequence === historySequence.current) {
        setHistoryLoading(false)
        setLoadingMore(false)
      }
    }
  }, [historyStatus])

  useEffect(() => {
    const controller = new AbortController()
    void loadHistory(undefined, controller.signal)
    return () => controller.abort()
  }, [loadHistory])

  const selectedCategory = useMemo(
    () => options?.categories.find((category) => category.id === selectedCategoryId) || null,
    [options, selectedCategoryId],
  )
  const dailyTopic = options?.categories.flatMap((category) => category.topics)[0]
  const recommendedTopic = options?.categories.find((category) => category.id === 'character-development')?.topics[0] || dailyTopic
  const practiceTopic = options?.categories.find((category) => category.id === 'christian-values')?.topics[0] || dailyTopic

  useEffect(() => {
    if (!selectedCategory || !pendingTopicFocus.current) return
    pendingTopicFocus.current = false
    topicHeadingRef.current?.focus({ preventScroll: true })
    topicPanelRef.current?.scrollIntoView?.({
      behavior: typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
      block: 'start',
    })
  }, [selectedCategory])

  const selectCategory = (categoryId: string) => {
    pendingTopicFocus.current = true
    setSelectedCategoryId(categoryId)
    setGenerationState('ready')
    setGenerationError('')
    setGeneratingTopicId('')
    generationRequest.current = null
  }

  const selectTopic = (topic?: BibleLearningTopic) => {
    if (topic) selectCategory(topic.category_id)
    else {
      const target = document.getElementById('bible-categories-title')
      if (typeof target?.scrollIntoView === 'function') target.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  }

  const generate = async (category: BibleLearningCategory, topic: BibleLearningTopic, retryUncertain = false) => {
    if (generationState === 'generating') return
    const signature = `${category.id}:${topic.id}:${difficulty}`
    if (!retryUncertain || generationState !== 'uncertain' || generationRequest.current?.signature !== signature) {
      generationRequest.current = { signature, id: requestId() }
    }
    setGenerationState('generating')
    setGenerationError('')
    setGeneratingTopicId(topic.id)
    try {
      const lesson = await apiClient.generateBibleLearningLesson({
        request_id: generationRequest.current.id,
        category_id: category.id,
        topic_id: topic.id,
        difficulty,
        question_count: 5,
      })
      generationRequest.current = null
      setGenerationState('ready')
      navigate(`/learner/bible/${lesson.assessment_id}`)
    } catch (caught) {
      const friendly = bibleLearningError(caught)
      setGenerationState(friendly.state)
      setGenerationError(friendly.message)
    }
  }

  const openLesson = (item: BibleLearningLibraryItem) => navigate(item.lesson_path)
  const openQuiz = (item: BibleLearningLibraryItem) => navigate(item.quiz_path, { state: { fromBibleLearning: true, bibleLessonPath: item.lesson_path } })

  return <div className="bible bible-dashboard">
    <BibleHeroSection />
    {loading ? <div className="bible-state" role="status">Loading Bible Learning…</div> : null}
    {error ? <div className="bible-state bible-state--error" role="alert"><h2>Bible Learning is unavailable</h2><p>{error}</p><button type="button" onClick={() => window.location.reload()}>Try Again</button></div> : null}
    {!loading && !error && options ? <>
      <div className="bible-dashboard__top">
        <ContinueBibleCard item={recentItem} onOpen={openLesson} onQuiz={openQuiz} onExplore={() => selectTopic(dailyTopic)} />
        <VerseOfTheDay reference={dailyTopic?.scripture_references[0]} topic={dailyTopic?.title} onExplore={() => selectTopic(dailyTopic)} />
      </div>

      <section className="bible-categories bible__explore" aria-labelledby="bible-categories-title">
        <div className="bible__section-head"><div><h2 className="bible__section-title" id="bible-categories-title">Explore Bible Learning</h2><p className="bible__section-sub">Choose a category and continue growing through curated Bible topics.</p></div><span className="bible__section-count">{options.categories.length} categories</span></div>
        {options.categories.length ? <div className="bible-categories__grid">{options.categories.map((category) => <BibleCategoryCard key={category.id} category={category} selected={category.id === selectedCategoryId} onSelect={() => selectCategory(category.id)} />)}</div> : <div className="bible-state"><h3>No categories are available</h3><p>Please try again later.</p></div>}
      </section>

      {selectedCategory ? <section ref={topicPanelRef} className="bible-topics" aria-labelledby="bible-topics-title">
        <div className="bible-section-heading"><div><p>{selectedCategory.name}</p><h2 ref={topicHeadingRef} tabIndex={-1} id="bible-topics-title">Choose a curated topic</h2></div><label>Difficulty<select value={difficulty} onChange={(event) => { setDifficulty(event.target.value as 'Easy' | 'Medium' | 'Hard'); setGenerationState('ready'); setGenerationError(''); setGeneratingTopicId(''); generationRequest.current = null }}><option>Easy</option><option>Medium</option><option>Hard</option></select></label></div>
        {generationState === 'generating' ? <LoadingIndicator label="AI is creating this Bible lesson and quiz. This may take a moment." className="bible-generation-status" /> : null}
        {generationError ? <div className={`bible-state bible-state--error bible-state--${generationState}`} role="alert"><p>{generationError}</p><div>{generationState === 'uncertain' ? <button type="button" onClick={() => void loadHistory()}>Check My Bible Learning</button> : null}<button type="button" disabled={!generatingTopicId} onClick={() => { const topic = selectedCategory.topics.find((item) => item.id === generatingTopicId); if (topic) void generate(selectedCategory, topic, generationState === 'uncertain') }}>Retry Safely</button></div></div> : null}
        {selectedCategory.topics.length ? <div className="bible-topics__grid">{selectedCategory.topics.map((topic) => <article className="bible-topic" key={topic.id}><span className="bible-topic__eyebrow">Curated Bible topic</span><h3>{topic.title}</h3><div><strong>Scripture references</strong><ul>{topic.scripture_references.map((reference) => <li key={reference}>{reference}</li>)}</ul></div><p>Available for Grade {options.grade} · 5 factual comprehension questions</p><button type="button" disabled={generationState === 'generating'} onClick={() => void generate(selectedCategory, topic)}>{generationState === 'generating' && generatingTopicId === topic.id ? <><LoadingIndicator compact label="" /> Creating Your Lesson…</> : 'Generate Lesson'}</button></article>)}</div> : <div className="bible-state"><h3>No topics are available in this category</h3><p>Choose another category or try again later.</p></div>}
      </section> : null}

      <div className="bible__bottom">
        <BibleRecommendedCard topic={recommendedTopic} onExplore={() => selectTopic(recommendedTopic)} />
        <BiblePracticeCard topic={practiceTopic} onExplore={() => selectTopic(practiceTopic)} />
        <BibleProgressCard items={items} hasMore={Boolean(nextCursor)} />
      </div>
    </> : null}
    <BibleLearningHistory items={items} loading={historyLoading} loadingMore={loadingMore} error={historyError} nextCursor={nextCursor} status={historyStatus} onStatusChange={setHistoryStatus} onOpenLesson={openLesson} onOpenQuiz={openQuiz} onLoadMore={() => { if (nextCursor) void loadHistory(nextCursor) }} onRetry={() => void loadHistory()} />
  </div>
}
