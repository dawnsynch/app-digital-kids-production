import { BarChartIcon } from '../components/icons/Icons'
import LearnerPageHeader from '../components/learner/LearnerPageHeader'
import ProgressAnalyticsView from '../components/progress/ProgressAnalyticsView'
import { useProgressAnalytics } from '../progress/useProgressAnalytics'

export default function ProgressPage() {
  const progress = useProgressAnalytics('learner')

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
  </div>
}
