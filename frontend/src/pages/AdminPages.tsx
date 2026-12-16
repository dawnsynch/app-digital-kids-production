import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { ApiError, apiClient } from '../api/client'
import type { AdminAIUsage, AdminAuditPage, AdminDashboard, AdminLearner, AdminPage, AdminParent, AdminSettings, AdminSystemHealth } from '../api/types'

function Page({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  return <section className="admin-page"><header><p className="admin-eyebrow">Operations console</p><h1>{title}</h1><p>{intro}</p></header>{children}</section>
}
function State({ error, loading }: { error: string; loading: boolean }) {
  if (loading) return <div className="admin-state">Loading verified data…</div>
  return error ? <div className="admin-alert admin-alert--error" role="alert">{error}</div> : null
}
function message(error: unknown) { return error instanceof ApiError ? error.message : 'The service is unavailable.' }
function Metric({ label, value }: { label: string; value: ReactNode }) { return <article className="admin-metric"><span>{label}</span><strong>{value}</strong></article> }
function Status({ active, activeLabel = 'Active', inactiveLabel = 'Suspended' }: { active: boolean; activeLabel?: string; inactiveLabel?: string }) { return <span className={`admin-status admin-status--${active ? 'good' : 'warn'}`}>{active ? activeLabel : inactiveLabel}</span> }

export function AdminDashboardPage() {
  const [period, setPeriod] = useState<'today' | '7d' | '30d'>('7d')
  const [data, setData] = useState<AdminDashboard | null>(null); const [error, setError] = useState('')
  useEffect(() => { setData(null); apiClient.adminDashboard(period).then(setData).catch((value) => setError(message(value))) }, [period])
  return <Page title="Operational overview" intro="Authoritative account, security, and AI activity signals."><div className="admin-toolbar"><label>Time period<select value={period} onChange={(event) => setPeriod(event.target.value as typeof period)}><option value="today">Today</option><option value="7d">Last 7 days</option><option value="30d">Last 30 days</option></select></label></div><State loading={!data && !error} error={error} />{data ? <><div className="admin-metrics"><Metric label="Parents" value={data.parents_total} /><Metric label="Suspended parents" value={data.parents_suspended} /><Metric label="Learners" value={data.learners_total} /><Metric label="Restricted learners" value={data.learners_restricted} /><Metric label="AI requests" value={data.ai_requests} /><Metric label="Failed operations" value={data.ai_failed} /><Metric label="Estimated cost" value={data.estimated_cost === null ? 'Unavailable' : `${data.cost_currency} ${data.estimated_cost}`} /><Metric label="Security events" value={data.recent_security_events} /></div><div className="admin-panel"><h2>Global AI availability</h2><Status active={data.effective_live_ai_enabled} activeLabel="Enabled" inactiveLabel="Disabled by effective controls" />{!data.ai_usage_complete ? <p>Some provider usage or cost metadata is unavailable; totals are not represented as zero.</p> : null}</div></> : null}</Page>
}

function Directory<T extends AdminParent | AdminLearner>({ kind, load }: { kind: 'Parents' | 'Learners'; load: (search: string, cursor?: number) => Promise<AdminPage<T>> }) {
  const [search, setSearch] = useState(''); const [data, setData] = useState<AdminPage<T> | null>(null); const [error, setError] = useState('')
  const refresh = useCallback((cursor?: number) => { setError(''); return load(search, cursor).then(setData).catch((value) => setError(message(value))) }, [load, search])
  useEffect(() => { void refresh() }, [refresh])
  const change = async (item: T) => {
    const active = item.is_active; const reason = window.prompt(`${active ? 'Suspend' : 'Reactivate'} ${'full_name' in item ? item.full_name : item.display_name}. Enter an audit reason (minimum 8 characters):`)
    if (!reason || reason.trim().length < 8 || !window.confirm(`Confirm ${active ? 'suspension' : 'reactivation'}? Active sessions may be revoked.`)) return
    try {
      if ('full_name' in item) await apiClient.changeAdminParentStatus(item.id, active ? 'suspend' : 'reactivate', item.status_version, reason)
      else await apiClient.changeAdminLearnerStatus(item.student_id, active ? 'suspend' : 'reactivate', item.status_version, reason)
      await refresh()
    } catch (value) { setError(message(value)) }
  }
  return <Page title={kind} intro={`Search and manage minimum-necessary ${kind.toLowerCase()} account data.`}><form className="admin-toolbar" onSubmit={(event) => { event.preventDefault(); void refresh() }}><label>Search<input value={search} onChange={(event) => setSearch(event.target.value)} placeholder={`Search ${kind.toLowerCase()}`} /></label><button>Search</button></form><State loading={!data && !error} error={error} />{data ? <div className="admin-table-wrap"><table><thead><tr><th>Name</th><th>Account</th><th>{kind === 'Parents' ? 'Learners / consented' : 'Parent / grade'}</th><th>Registered</th><th>Action</th></tr></thead><tbody>{data.items.map((item) => <tr key={'full_name' in item ? item.id : item.student_id}><td><strong>{'full_name' in item ? item.full_name : item.display_name}</strong><small>{'full_name' in item ? item.email : `Learner #${item.student_id}`}</small></td><td><Status active={item.is_active} /></td><td>{'full_name' in item ? `${item.learner_count} / ${item.consented_learner_count}` : `${item.parent_name ?? 'Unavailable'} / Grade ${item.grade}`}</td><td>{new Date(item.created_at).toLocaleDateString()}</td><td><button className="admin-link-button" onClick={() => void change(item)}>{item.is_active ? 'Suspend' : 'Reactivate'}</button></td></tr>)}</tbody></table>{!data.items.length ? <div className="admin-state">No matching accounts.</div> : null}{data.next_cursor ? <button onClick={() => void refresh(data.next_cursor ?? undefined)}>Next page</button> : null}</div> : null}</Page>
}
export function AdminParentsPage() { return <Directory kind="Parents" load={apiClient.adminParents} /> }
export function AdminLearnersPage() { return <Directory kind="Learners" load={apiClient.adminLearners} /> }

export function AdminAIUsagePage() {
  const [data, setData] = useState<AdminAIUsage | null>(null); const [error, setError] = useState('')
  useEffect(() => { apiClient.adminAIUsage().then(setData).catch((value) => setError(message(value))) }, [])
  return <Page title="AI usage" intro="Provider usage metadata and versioned cost estimates—not billing records."><State loading={!data && !error} error={error} />{data ? <><div className="admin-metrics"><Metric label="Requests" value={data.total_requests} /><Metric label="Successful" value={data.successful_requests} /><Metric label="Failed" value={data.failed_requests} /><Metric label="Input tokens" value={data.input_tokens ?? 'Unavailable'} /><Metric label="Output tokens" value={data.output_tokens ?? 'Unavailable'} /><Metric label="Estimated cost" value={data.estimated_cost ?? 'Unavailable'} /></div><div className="admin-panel"><h2>Usage by operation</h2>{data.by_operation.length ? data.by_operation.map((item) => <p key={item.key}><strong>{item.key}</strong>: {item.requests} requests · {item.estimated_cost ?? 'cost unavailable'}{item.cost_complete ? '' : ' (partial)'}</p>) : <p>No recorded provider operations.</p>}</div><div className="admin-table-wrap"><table><thead><tr><th>Operation</th><th>Model</th><th>Status</th><th>Tokens</th><th>Estimated cost</th><th>UTC time</th></tr></thead><tbody>{data.items.map((item) => <tr key={item.id}><td>{item.operation_type}</td><td>{item.model ?? 'Unavailable'}</td><td>{item.provider_status}</td><td>{item.input_tokens === null || item.output_tokens === null ? 'Unavailable' : `${item.input_tokens + item.output_tokens}`}</td><td>{item.estimated_cost === null ? 'Unavailable' : `${item.currency} ${item.estimated_cost}`}</td><td>{new Date(item.created_at).toISOString()}</td></tr>)}</tbody></table></div></> : null}</Page>
}

export function AdminSettingsPage() {
  const [data, setData] = useState<AdminSettings | null>(null); const [quota, setQuota] = useState(1); const [reason, setReason] = useState(''); const [feedback, setFeedback] = useState(''); const [error, setError] = useState('')
  const load = useCallback(() => apiClient.adminSettings().then((value) => { setData(value); setQuota(value.max_ai_requests_per_learner_per_day) }).catch((value) => setError(message(value))), [])
  useEffect(() => { void load() }, [load])
  const save = async () => { if (!data) return; setError(''); setFeedback(''); try { const next = await apiClient.updateAdminSettings({ expected_version: data.version, reason, confirm_sensitive_change: quota > data.max_ai_requests_per_learner_per_day, max_ai_requests_per_learner_per_day: quota }); setData(next); setFeedback('Operational settings updated and audited.'); setReason('') } catch (value) { setError(message(value)) } }
  return <Page title="System settings" intro="Runtime controls can only narrow deployment security restrictions."><State loading={!data && !error} error={error} />{data ? <div className="admin-panel admin-form"><div className="admin-control-summary"><Status active={data.effective_live_ai_enabled} activeLabel="Live AI available" inactiveLabel="Live AI disabled" /><span>Deployment: {data.deployment_live_ai_enabled ? 'enabled' : 'disabled'} · Runtime: {data.runtime_live_ai_enabled ? 'enabled' : 'disabled'}</span></div><label>Maximum AI requests per learner/day<input type="number" min="1" max="1000" value={quota} onChange={(event) => setQuota(Number(event.target.value))} /></label><label>Mandatory change reason<textarea minLength={8} value={reason} onChange={(event) => setReason(event.target.value)} /></label>{feedback ? <div className="admin-alert admin-alert--success">{feedback}</div> : null}<button disabled={reason.trim().length < 8} onClick={() => void save()}>Save version {data.version + 1}</button><p>Allowed models: {data.allowed_openai_models.join(', ') || 'None'}. Changes use optimistic concurrency; reload after a conflict.</p></div> : null}</Page>
}

export function AdminAuditPageView() {
  const [data, setData] = useState<AdminAuditPage | null>(null); const [filter, setFilter] = useState(''); const [error, setError] = useState('')
  const load = () => apiClient.adminAudit(filter).then(setData).catch((value) => setError(message(value)))
  useEffect(() => { void load() }, []) // eslint-disable-line react-hooks/exhaustive-deps
  return <Page title="Security audit" intro="Append-only security and privileged-action events with sensitive metadata excluded."><form className="admin-toolbar" onSubmit={(event) => { event.preventDefault(); void load() }}><label>Event type<input value={filter} onChange={(event) => setFilter(event.target.value)} placeholder="parent_suspended" /></label><button>Filter</button></form><State loading={!data && !error} error={error} />{data ? <div className="admin-table-wrap"><table><thead><tr><th>Event</th><th>Outcome</th><th>Actor / target</th><th>Description</th><th>UTC time</th></tr></thead><tbody>{data.items.map((item) => <tr key={item.id}><td>{item.event_type}</td><td>{item.outcome}</td><td>{item.actor_reference ?? '—'} / {item.target_reference ?? '—'}</td><td>{item.description}</td><td>{new Date(item.created_at).toISOString()}</td></tr>)}</tbody></table></div> : null}</Page>
}

export function AdminSystemPage() {
  const [data, setData] = useState<AdminSystemHealth | null>(null); const [error, setError] = useState('')
  useEffect(() => { apiClient.adminSystemHealth().then(setData).catch((value) => setError(message(value))) }, [])
  return <Page title="System health" intro="Non-secret service indicators; no billable provider health calls are made."><State loading={!data && !error} error={error} />{data ? <><div className="admin-metrics"><Metric label="Overall" value={data.status} /><Metric label="API" value={data.api} /><Metric label="Database" value={data.database} /><Metric label="Schema" value={data.schema_current ? 'Current' : 'Attention required'} /><Metric label="AI provider" value={data.ai_provider} /><Metric label="Recent AI failures" value={data.recent_ai_failures} /></div>{data.warnings.map((warning) => <div className="admin-alert" key={warning}>{warning}</div>)}</> : null}</Page>
}
