import type { BibleLearningLibraryItem, LearningLibraryStatus } from '../../api/types'
import { bibleActionLabel, bibleLearningDate, biblePrimaryAction, bibleStatusLabel } from '../../bible/bibleLearning'

export default function BibleLearningHistory({
  items, loading, loadingMore, error, nextCursor, status, onStatusChange,
  onOpenLesson, onOpenQuiz, onLoadMore, onRetry,
}: {
  items: BibleLearningLibraryItem[]
  loading: boolean
  loadingMore: boolean
  error: string
  nextCursor: string | null
  status: '' | LearningLibraryStatus
  onStatusChange: (status: '' | LearningLibraryStatus) => void
  onOpenLesson: (item: BibleLearningLibraryItem) => void
  onOpenQuiz: (item: BibleLearningLibraryItem) => void
  onLoadMore: () => void
  onRetry: () => void
}) {
  return <section className="bible-history" aria-labelledby="bible-history-title">
    <div className="bible-section-heading">
      <div><p>Saved for this learner</p><h2 id="bible-history-title">My Bible Learning</h2></div>
      <label>Status<select value={status} onChange={(event) => onStatusChange(event.target.value as '' | LearningLibraryStatus)}><option value="">All lessons</option><option value="ready">Quiz ready</option><option value="submitted">Submitted</option><option value="marking">Being marked</option><option value="marking_failed">Marking needs retry</option><option value="needs_review">Needs parent review</option><option value="marked">Awaiting release</option><option value="released">Feedback released</option></select></label>
    </div>
    {loading ? <div className="bible-state" role="status">Loading your saved Bible lessons…</div> : null}
    {error ? <div className="bible-state bible-state--error" role="alert"><p>{error}</p><button type="button" onClick={onRetry}>Try Again</button></div> : null}
    {!loading && !error && items.length === 0 ? <div className="bible-state"><span aria-hidden="true">📚</span><h3>No saved lessons yet</h3><p>Choose a curated topic above to create your first Bible lesson.</p></div> : null}
    {!loading && !error && items.length ? <div className="bible-history__grid">{items.map((item) => {
      const primary = biblePrimaryAction(item)
      return <article className="bible-history-card" key={item.assessment_id}>
        <div className="bible-history-card__top"><span>{item.category}</span><em>{bibleStatusLabel(item.assessment_status)}</em></div>
        <h3>{item.lesson_title}</h3><p>{item.topic}</p>
        <ul aria-label="Scripture references">{item.scripture_references.map((reference) => <li key={reference}>{reference}</li>)}</ul>
        <time dateTime={item.created_at}>{bibleLearningDate(item.created_at)} (Africa/Nairobi)</time>
        <div className="bible-history-card__actions"><button type="button" onClick={() => onOpenLesson(item)}>Open Lesson</button>{primary ? <button type="button" className="is-primary" onClick={() => onOpenQuiz(item)}>{bibleActionLabel(primary)}</button> : null}</div>
      </article>
    })}</div> : null}
    {nextCursor && !error ? <button className="bible-history__more" type="button" disabled={loadingMore} onClick={onLoadMore}>{loadingMore ? 'Loading…' : 'Load More Lessons'}</button> : null}
  </section>
}
