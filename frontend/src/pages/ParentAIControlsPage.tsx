import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { apiClient } from '../api/client'
import type { HouseholdAISettings, LearnerAISettings, ParentAISettings } from '../api/types'

const message = (value: unknown) => value instanceof Error ? value.message : 'AI controls could not be updated.'
const resetLabel = (value: string) => new Intl.DateTimeFormat('en-KE', { timeZone: 'Africa/Nairobi', hour: 'numeric', minute: '2-digit' }).format(new Date(value))

function LearnerControlCard({ learner, onSaved }: { learner: LearnerAISettings; onSaved: (value: LearnerAISettings) => void }) {
  const [draft, setDraft] = useState(learner)
  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)
  const [feedback, setFeedback] = useState('')
  const [error, setError] = useState('')
  useEffect(() => setDraft(learner), [learner])

  const save = async () => {
    if (reason.trim().length < 8) return
    const restricts = !draft.allow_self_directed_generation || !draft.allow_bible_generation
      || draft.daily_academic_lesson_limit < learner.daily_academic_lesson_limit
      || draft.daily_practice_limit < learner.daily_practice_limit
    if (restricts && !window.confirm(`Apply these AI restrictions for ${learner.learner_name}?`)) return
    setSaving(true); setError(''); setFeedback('')
    try {
      const saved = await apiClient.updateLearnerAISettings(learner.student_id, {
        expected_version: learner.version,
        daily_academic_lesson_limit: draft.daily_academic_lesson_limit,
        daily_practice_limit: draft.daily_practice_limit,
        max_practice_questions: draft.max_practice_questions,
        allow_self_directed_generation: draft.allow_self_directed_generation,
        allow_bible_generation: draft.allow_bible_generation,
        reason,
      })
      onSaved(saved); setFeedback('Learner AI controls saved.'); setReason('')
    } catch (value) { setError(message(value)) } finally { setSaving(false) }
  }

  const reset = async () => {
    if (!window.confirm(`Reset ${learner.learner_name}'s AI controls to current platform defaults?`)) return
    setSaving(true); setError(''); setFeedback('')
    try { const saved = await apiClient.resetLearnerAISettings(learner.student_id, learner.version); onSaved(saved); setFeedback('Platform defaults restored.') }
    catch (value) { setError(message(value)) } finally { setSaving(false) }
  }

  return <article className="parent-ai__card" aria-labelledby={`learner-ai-${learner.student_id}`}>
    <div className="parent-ai__card-head"><div><span>Grade {learner.grade}</span><h2 id={`learner-ai-${learner.student_id}`}>{learner.learner_name}</h2></div><strong>{learner.usage.learner_remaining} AI requests left today</strong></div>
    <div className="parent-ai__allowance-grid" aria-label={`${learner.learner_name} remaining allowances`}>
      <div><small>Lessons remaining</small><b>{learner.usage.lesson_remaining}</b></div><div><small>Practice remaining</small><b>{learner.usage.practice_remaining}</b></div><div><small>Household remaining</small><b>{learner.usage.household_remaining}</b></div>
    </div>
    <p className="parent-ai__reset">Allowances reset at {resetLabel(learner.usage.reset_at)} Nairobi time.</p>
    <div className="parent-ai__switches">
      <label><input type="checkbox" checked={draft.allow_self_directed_generation} onChange={(event) => setDraft({ ...draft, allow_self_directed_generation: event.target.checked })} /><span>Allow self-directed AI generation<small>Lets this learner create new AI lessons and Practice.</small></span></label>
      <label><input type="checkbox" checked={draft.allow_bible_generation} onChange={(event) => setDraft({ ...draft, allow_bible_generation: event.target.checked })} /><span>Allow Bible Learning generation<small>Saved Bible lessons remain readable when disabled.</small></span></label>
    </div>
    <div className="parent-ai__fields">
      <label>Maximum AI lessons per day<input type="number" min="0" max={draft.effective.learner_daily_limit} value={draft.daily_academic_lesson_limit} onChange={(event) => setDraft({ ...draft, daily_academic_lesson_limit: Number(event.target.value) })} /><small>Effective maximum: {draft.effective.academic_lesson_daily_limit}</small></label>
      <label>Maximum Practice generations per day<input type="number" min="0" max={draft.effective.learner_daily_limit} value={draft.daily_practice_limit} onChange={(event) => setDraft({ ...draft, daily_practice_limit: Number(event.target.value) })} /><small>Effective maximum: {draft.effective.practice_daily_limit}</small></label>
      <label>Maximum questions per Practice<input type="number" min="1" max={draft.effective.max_practice_questions} value={draft.max_practice_questions} onChange={(event) => setDraft({ ...draft, max_practice_questions: Number(event.target.value) })} /><small>Platform maximum: {draft.effective.max_practice_questions}</small></label>
    </div>
    <label className="parent-ai__reason">Reason for this change<textarea minLength={8} maxLength={240} value={reason} onChange={(event) => setReason(event.target.value)} placeholder="For example: Adjusting today's learning routine" /></label>
    {error ? <div className="parent-ai__alert parent-ai__alert--error" role="alert">{error}</div> : null}{feedback ? <div className="parent-ai__alert parent-ai__alert--success" role="status">{feedback}</div> : null}
    <div className="parent-ai__actions"><button type="button" className="is-primary" disabled={saving || reason.trim().length < 8} onClick={() => void save()}>{saving ? 'Saving…' : 'Save learner controls'}</button><button type="button" disabled={saving} onClick={() => { setDraft(learner); setReason(''); setError(''); setFeedback('') }}>Cancel changes</button><button type="button" disabled={saving} onClick={() => void reset()}>Reset to defaults</button></div>
  </article>
}

export default function ParentAIControlsPage() {
  const navigate = useNavigate()
  const [data, setData] = useState<ParentAISettings | null>(null)
  const [household, setHousehold] = useState<HouseholdAISettings | null>(null)
  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')
  const load = useCallback(() => apiClient.parentAISettings().then((value) => { setData(value); setHousehold(value.household); setError('') }).catch((value) => setError(message(value))), [])
  useEffect(() => { void load() }, [load])
  const saveHousehold = async () => {
    if (!household || reason.trim().length < 8) return
    setSaving(true); setError(''); setFeedback('')
    try { const saved = await apiClient.updateHouseholdAISettings({ expected_version: household.version, daily_generation_limit: household.daily_generation_limit, daily_cost_ceiling_usd: household.daily_cost_ceiling_usd, reason }); setHousehold(saved); setData((current) => current ? { ...current, household: saved } : current); setFeedback('Household AI allowance saved.'); setReason('') }
    catch (value) { setError(message(value)) } finally { setSaving(false) }
  }
  return <main className="parent-ai" aria-labelledby="parent-ai-title">
    <header className="parent-ai__hero"><div><p>Parent controls</p><h1 id="parent-ai-title">AI Learning Controls</h1><span>Set healthy daily boundaries. Dawnsynch platform safety and spending limits always take precedence.</span></div><nav><button type="button" onClick={() => navigate('/parent/ai-usage')}>View AI usage</button><button type="button" onClick={() => navigate('/parent/dashboard')}>Dashboard</button></nav></header>
    {!data && !error ? <div className="parent-ai__loading" role="status">Loading authoritative AI controls…</div> : null}
    {error && !data ? <div className="parent-ai__alert parent-ai__alert--error" role="alert">{error}<button type="button" onClick={() => void load()}>Try again</button></div> : null}
    {household ? <section className="parent-ai__household" aria-labelledby="household-controls-title">
      <div className="parent-ai__section-head"><div><p>Shared across every learner</p><h2 id="household-controls-title">Household allowance</h2></div><strong>{household.effective_daily_generation_limit} effective requests/day</strong></div>
      <div className="parent-ai__fields"><label>Daily household request allowance<input type="number" min="1" max={household.platform_daily_generation_maximum} value={household.daily_generation_limit} onChange={(event) => setHousehold({ ...household, daily_generation_limit: Number(event.target.value) })} /><small>Platform maximum: {household.platform_daily_generation_maximum}</small></label><label>Household estimated daily spending ceiling (USD)<input type="number" min="0.01" step="0.01" value={household.daily_cost_ceiling_usd ?? ''} placeholder="No parent ceiling" onChange={(event) => setHousehold({ ...household, daily_cost_ceiling_usd: event.target.value || null })} /><small>{household.platform_daily_spend_ceiling_usd ? `Platform ceiling: USD ${household.platform_daily_spend_ceiling_usd}` : 'Dawnsynch has not published a parent-visible cost ceiling.'}</small></label></div>
      <label className="parent-ai__reason">Reason for this change<textarea minLength={8} maxLength={240} value={reason} onChange={(event) => setReason(event.target.value)} /></label>
      {error && data ? <div className="parent-ai__alert parent-ai__alert--error" role="alert">{error}</div> : null}{feedback ? <div className="parent-ai__alert parent-ai__alert--success" role="status">{feedback}</div> : null}
      <div className="parent-ai__actions"><button type="button" className="is-primary" disabled={saving || reason.trim().length < 8} onClick={() => void saveHousehold()}>{saving ? 'Saving…' : 'Save household controls'}</button><button type="button" disabled={saving} onClick={() => { setHousehold(data?.household ?? null); setReason(''); setError(''); setFeedback('') }}>Cancel changes</button></div>
    </section> : null}
    {data?.learners.map((learner) => <LearnerControlCard key={learner.student_id} learner={learner} onSaved={(saved) => setData((current) => current ? { ...current, learners: current.learners.map((item) => item.student_id === saved.student_id ? saved : item) } : current)} />)}
  </main>
}
