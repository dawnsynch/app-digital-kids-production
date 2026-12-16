import type { BibleLearningLibraryItem } from '../../api/types'

export default function BibleProgressCard({ items, hasMore }: { items: BibleLearningLibraryItem[]; hasMore: boolean }) {
  const ready = items.filter((item) => item.assessment_status === 'ready').length
  const released = items.filter((item) => item.assessment_status === 'released').length

  return <section className="bible__progress">
    <div className="bible__progress-head"><h3 className="bible__progress-title">My Bible Learning Progress</h3><span className="bible__progress-scope">Loaded lessons</span></div>
    <div className="bible__progress-stats">
      <div className="bible__progress-stat"><span className="bible__progress-stat-value">{items.length}</span><span className="bible__progress-stat-label">Lessons shown</span></div>
      <div className="bible__progress-stat"><span className="bible__progress-stat-value">{ready}</span><span className="bible__progress-stat-label">Quizzes ready</span></div>
      <div className="bible__progress-stat"><span className="bible__progress-stat-value">{released}</span><span className="bible__progress-stat-label">Feedback released</span></div>
    </div>
    <div className="bible__progress-empty"><span aria-hidden="true">📚</span><p>{items.length ? 'Your saved lessons and released feedback appear below.' : 'Create a lesson to begin building your Bible Learning history.'}</p>{hasMore ? <small>More saved lessons are available in history.</small> : null}</div>
  </section>
}
