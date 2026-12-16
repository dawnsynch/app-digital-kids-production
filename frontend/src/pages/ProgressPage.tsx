import { BarChartIcon } from '../components/icons/Icons'
import LearnerPageHeader from '../components/learner/LearnerPageHeader'
import ProgressAnalyticsView from '../components/progress/ProgressAnalyticsView'
import { useProgressAnalytics } from '../progress/useProgressAnalytics'

export default function ProgressPage() {
  const progress = useProgressAnalytics('learner')
  const completed = progress.summary?.completed_assessments || 0
  const milestones = [
    { count: 1, title: 'First released result', detail: 'Complete an assessment and have a parent review and release it.' },
    { count: 5, title: 'Five released results', detail: 'Build a record of five parent-reviewed assessment results.' },
    { count: 10, title: 'Ten released results', detail: 'Reach ten parent-reviewed assessment results.' },
  ]

  return <div className="learner-page progress-page">
    <LearnerPageHeader icon={BarChartIcon} title="My Progress" subtitle="Real performance from assessments reviewed and released by your parent." />
    {progress.loading ? <section className="learner-panel analytics-state" role="status"><span className="analytics-spinner" />Loading released progress…</section> : null}
    {progress.error ? <section className="learner-panel analytics-state analytics-state--error" role="alert"><p>{progress.error}</p><button className="learner-btn" type="button" onClick={() => void progress.reload()}>Try again</button></section> : null}
    {!progress.loading && !progress.error && progress.summary ? <ProgressAnalyticsView
      summary={progress.summary} subjects={progress.subjects} strands={progress.strands}
      history={progress.history.items} nextCursor={progress.history.next_cursor} trend={progress.trend}
      subject={progress.subject} period={progress.period} loadingMore={progress.loadingMore}
      onSubjectChange={progress.setSubject} onPeriodChange={progress.setPeriod}
      onLoadMore={() => void progress.loadMore()}
    /> : null}
    {!progress.loading && !progress.error && progress.summary ? <section className="learner-panel learning-milestones" aria-labelledby="learning-milestones-title">
      <h2 id="learning-milestones-title">Learning Milestones</h2>
      <p>Milestones use released assessment results only—no invented points, badges or streaks.</p>
      <div className="learning-milestones__grid">{milestones.map((milestone) => {
        const earned = completed >= milestone.count
        return <article key={milestone.count} className={earned ? 'is-earned' : undefined}>
          <span aria-hidden="true">{earned ? '✅' : '○'}</span>
          <strong>{milestone.title}</strong>
          <small>{earned ? `Earned with ${completed} released results.` : milestone.detail}</small>
        </article>
      })}</div>
    </section> : null}
  </div>
}
