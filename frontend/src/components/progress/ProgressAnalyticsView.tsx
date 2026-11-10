import type { AssessmentHistoryItem, PerformanceGroup, PerformanceTrendResponse, ProgressAnalyticsSummary } from '../../api/types'
import type { ProgressPeriod } from '../../progress/useProgressAnalytics'
import ProgressBar from '../learner/ProgressBar'
import SectionHeading from '../learner/SectionHeading'

type Props = {
  summary: ProgressAnalyticsSummary
  subjects: PerformanceGroup[]
  strands: PerformanceGroup[]
  history: AssessmentHistoryItem[]
  nextCursor: string | null
  trend: PerformanceTrendResponse | null
  subject: string
  period: ProgressPeriod
  loadingMore: boolean
  onSubjectChange: (value: string) => void
  onPeriodChange: (value: ProgressPeriod) => void
  onLoadMore: () => void
  onOpenAssessment?: (assessmentId: number) => void
}

const classLabels = {
  strong: 'Strong', developing: 'Developing', needs_practice: 'Needs practice', insufficient_data: 'More evidence needed',
} as const

function dateLabel(value: string) {
  return new Intl.DateTimeFormat('en-KE', { timeZone: 'Africa/Nairobi', day: 'numeric', month: 'short', year: 'numeric' }).format(new Date(value))
}

export default function ProgressAnalyticsView(props: Props) {
  const availableSubjects = [...new Set([...props.subjects.map((item) => item.subject), ...props.strands.map((item) => item.subject)])]
  const chartPoints = props.history.slice().reverse().slice(-10)

  return <>
    <section className="learner-panel analytics-summary" aria-labelledby="analytics-summary-title">
      <SectionHeading title="Released assessment performance" subtitle="Only results reviewed and released by your parent are included." />
      <h2 id="analytics-summary-title" className="sr-only">Performance summary</h2>
      <div className="analytics-metrics">
        <article><span aria-hidden="true">✅</span><strong>{props.summary.completed_assessments}</strong><small>Released assessments</small></article>
        <article><span aria-hidden="true">📈</span><strong>{props.summary.average_percentage === null ? '—' : `${props.summary.average_percentage}%`}</strong><small>Average score</small></article>
        <article><span aria-hidden="true">🎯</span><strong>{props.summary.latest_percentage === null ? '—' : `${props.summary.latest_percentage}%`}</strong><small>Latest score</small></article>
      </div>
      {props.summary.completed_assessments === 0 ? <div className="analytics-empty"><span aria-hidden="true">📚</span><h3>No released results yet</h3><p>Submitted or marked work appears here only after parent review and release.</p></div> : null}
    </section>

    <section className="learner-panel analytics-filters" aria-label="Progress filters">
      <label>Subject<select value={props.subject} onChange={(event) => props.onSubjectChange(event.target.value)}><option value="">All subjects</option>{availableSubjects.map((item) => <option key={item} value={item}>{item}</option>)}</select></label>
      <label>Period<select value={props.period} onChange={(event) => props.onPeriodChange(event.target.value as ProgressPeriod)}><option value="all">All released results</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option></select></label>
    </section>

    {props.summary.completed_assessments > 0 ? <>
      <section className="learner-section subjects-progress">
        <SectionHeading title="Subject performance" subtitle="Average score across released assessments. Classification needs at least three results." />
        <div className="subject-progress-grid">
          {props.subjects.map((item) => <article className="subject-progress-card" key={item.subject}>
            <div className="subject-progress-card__head"><span className="learner-icon learner-icon--blue" aria-hidden="true">📘</span><strong>{item.subject}</strong><em>{classLabels[item.classification]}</em></div>
            <div className="subject-progress-card__progress"><ProgressBar value={item.average_percentage} label={`${item.subject} average score`} /><b>{item.average_percentage}%</b></div>
            <p>{item.assessment_count} released {item.assessment_count === 1 ? 'assessment' : 'assessments'}</p><small>Latest score: <strong>{item.latest_percentage}%</strong></small>
          </article>)}
        </div>
      </section>

      <section className="learner-panel analytics-chart" aria-labelledby="score-history-title">
        <SectionHeading title="Score history" subtitle="Each bar is one released assessment; this is descriptive history, not a curriculum completion measure." />
        <h2 id="score-history-title" className="sr-only">Historical score chart</h2>
        <div className="analytics-bars" role="img" aria-label={chartPoints.map((item) => `${item.subject} ${dateLabel(item.released_at)}: ${item.percentage}%`).join('; ')}>
          {chartPoints.map((item) => <div key={item.assessment_id}><span style={{ height: `${Math.max(item.percentage, 3)}%` }} title={`${item.subject}: ${item.percentage}%`} /><small>{dateLabel(item.released_at).replace(/ 2026$/, '')}</small></div>)}
        </div>
        {props.trend ? <p className="analytics-trend-note">{props.trend.status === 'available' ? `${props.trend.key}: ${props.trend.direction} (${props.trend.delta_percentage_points! > 0 ? '+' : ''}${props.trend.delta_percentage_points} percentage points).` : `${props.trend.key}: at least four released assessments are needed for an improvement trend.`}</p> : <p className="analytics-trend-note">Choose a subject to calculate a comparable improvement trend.</p>}
      </section>

      <section className="learner-panel analytics-topics">
        <SectionHeading title="Assessment strand/topic performance" subtitle="Topics reflect the assessment-level CBC strand saved when practice was generated." />
        {props.strands.length ? <div className="analytics-topic-grid">{props.strands.map((item) => <article key={`${item.subject}:${item.strand}`}><div><strong>{item.strand}</strong><small>{item.subject} · {item.assessment_count} released</small></div><b>{item.average_percentage}%</b><span>{classLabels[item.classification]}</span></article>)}</div> : <p className="analytics-muted">No topic results match these filters.</p>}
      </section>

      <section className="learner-panel analytics-history">
        <SectionHeading title="Released assessment history" subtitle="Newest released result first." />
        <div className="analytics-history-list">{props.history.map((item) => <article key={item.assessment_id}><div><strong>{item.subject} · {item.strand}</strong><small>Grade {item.grade} · Term {item.term} · Released {dateLabel(item.released_at)}</small></div><b>{item.score}/{item.total_marks} <span>({item.percentage}%)</span></b>{props.onOpenAssessment ? <button type="button" onClick={() => props.onOpenAssessment?.(item.assessment_id)}>View assessment</button> : null}</article>)}</div>
        {props.nextCursor ? <button className="learner-btn analytics-load-more" type="button" disabled={props.loadingMore} onClick={props.onLoadMore}>{props.loadingMore ? 'Loading…' : 'Load more results'}</button> : null}
      </section>
    </> : null}
  </>
}
