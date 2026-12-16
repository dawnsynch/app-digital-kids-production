import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiClient } from '../api/client'
import type { ParentAIUsage } from '../api/types'

const labels: Record<string, string> = {
  academic_lesson_generation: 'AI lessons', practice_question_generation: 'Practice',
  parent_assignment_generation: 'Assignments', assessment_marking: 'AI marking',
  bible_lesson_generation: 'Bible Learning', academic_question_generation: 'Revision questions',
}

export default function ParentAIUsagePage() {
  const navigate = useNavigate()
  const [period, setPeriod] = useState<'today' | '7d' | '30d'>('today')
  const [data, setData] = useState<ParentAIUsage | null>(null)
  const [error, setError] = useState('')
  const load = useCallback(() => apiClient.parentAIUsage(period).then((value) => { setData(value); setError('') }).catch((value) => setError(value instanceof Error ? value.message : 'Usage could not be loaded.')), [period])
  useEffect(() => { void load() }, [load])
  return <main className="parent-ai parent-ai--usage" aria-labelledby="parent-ai-usage-title">
    <header className="parent-ai__hero"><div><p>Authoritative allowances</p><h1 id="parent-ai-usage-title">Household AI Usage</h1><span>Request limits, token usage, and estimated provider cost are different measures. Estimates are not invoices or commercial credits.</span></div><nav><button type="button" onClick={() => navigate('/parent/ai-controls')}>AI Controls</button><button type="button" onClick={() => navigate('/parent/dashboard')}>Dashboard</button></nav></header>
    <div className="parent-ai__period"><label>Time period<select value={period} onChange={(event) => setPeriod(event.target.value as typeof period)}><option value="today">Today</option><option value="7d">Last 7 days</option><option value="30d">Last 30 days</option></select></label></div>
    {!data && !error ? <div className="parent-ai__loading" role="status">Loading household usage…</div> : null}
    {error ? <div className="parent-ai__alert parent-ai__alert--error" role="alert">{error}<button type="button" onClick={() => void load()}>Try again</button></div> : null}
    {data ? <>
      <section className="parent-ai__metrics" aria-label="Household AI usage summary"><article><small>Requests in period</small><strong>{data.requests}</strong></article><article><small>Requests today</small><strong>{data.requests_today}</strong></article><article><small>Allowance denials today</small><strong>{data.quota_denials_today}</strong></article><article><small>Estimated provider cost</small><strong>{data.estimated_cost_usd === null ? 'Unavailable' : `USD ${data.estimated_cost_usd}`}</strong></article></section>
      {!data.cost_complete ? <div className="parent-ai__notice">Some provider usage or pricing is unavailable. Missing cost is never shown as zero.</div> : null}
      <div className="parent-ai__usage-columns"><section className="parent-ai__household"><h2>Usage by learner</h2>{data.by_learner.length ? data.by_learner.map((item) => <div className="parent-ai__usage-row" key={item.student_id}><span><strong>{item.learner_name}</strong><small>{item.requests} requests</small></span><b>{item.estimated_cost_usd === null ? 'Cost unavailable' : `USD ${item.estimated_cost_usd}`}</b></div>) : <p>No AI operations in this period.</p>}</section><section className="parent-ai__household"><h2>Usage by learning activity</h2>{data.by_operation.length ? data.by_operation.map((item) => <div className="parent-ai__usage-row" key={item.operation_type}><span><strong>{labels[item.operation_type] ?? item.operation_type.replace(/_/g, ' ')}</strong><small>{item.requests} requests</small></span><b>{item.estimated_cost_usd === null ? 'Cost unavailable' : `USD ${item.estimated_cost_usd}`}</b></div>) : <p>No activity recorded.</p>}</section></div>
      <section className="parent-ai__history"><h2>Recent AI operations</h2><div className="parent-ai__table-wrap"><table><thead><tr><th>Activity</th><th>Status</th><th>Tokens</th><th>Estimated cost</th><th>Time</th></tr></thead><tbody>{data.recent.map((item) => <tr key={item.id}><td>{labels[item.operation_type] ?? item.operation_type.replace(/_/g, ' ')}</td><td>{item.provider_status}</td><td>{item.input_tokens === null || item.output_tokens === null ? 'Unavailable' : item.input_tokens + item.output_tokens}</td><td>{item.cost_available ? `USD ${item.estimated_cost_usd}` : 'Unavailable'}</td><td>{new Date(item.created_at).toLocaleString('en-KE', { timeZone: 'Africa/Nairobi' })}</td></tr>)}</tbody></table></div>{!data.recent.length ? <p>No recent AI operations.</p> : null}</section>
    </> : null}
  </main>
}
