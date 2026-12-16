import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, apiClient } from '../api/client'
import type { AssessmentHistoryPage, PerformanceGroup, PerformanceTrendResponse, ProgressAnalyticsSummary, ProgressFilters } from '../api/types'

export type ProgressRole = 'learner' | 'parent'
export type ProgressPeriod = 'all' | '30' | '90'

function periodFilters(period: ProgressPeriod, subject: string): ProgressFilters {
  const filters: ProgressFilters = subject ? { subject } : {}
  if (period !== 'all') {
    const from = new Date()
    from.setUTCDate(from.getUTCDate() - Number(period))
    filters.releasedFrom = from.toISOString()
  }
  return filters
}

export function progressError(error: unknown) {
  if (error instanceof ApiError && error.status === 401) return 'Your session expired. Please sign in again.'
  if (error instanceof ApiError && (error.status === 403 || error.status === 404)) return 'Progress for this learner is not available to this account.'
  return 'Progress could not be loaded. Check your connection and try again.'
}

export function useProgressAnalytics(role: ProgressRole, studentId?: number) {
  const [summary, setSummary] = useState<ProgressAnalyticsSummary | null>(null)
  const [subjects, setSubjects] = useState<PerformanceGroup[]>([])
  const [strands, setStrands] = useState<PerformanceGroup[]>([])
  const [history, setHistory] = useState<AssessmentHistoryPage>({ items: [], next_cursor: null })
  const [trend, setTrend] = useState<PerformanceTrendResponse | null>(null)
  const [subject, setSubject] = useState('')
  const [period, setPeriod] = useState<ProgressPeriod>('all')
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const requestVersion = useRef(0)
  const ready = role === 'learner' || studentId !== undefined

  const endpoints = useCallback((filters: ProgressFilters) => {
    if (role === 'learner') {
      return {
        summary: apiClient.learnerProgressSummary(filters),
        subjects: apiClient.learnerSubjectPerformance(filters),
        strands: apiClient.learnerStrandPerformance(filters),
        history: apiClient.learnerProgressHistory(filters),
        trend: subject ? apiClient.learnerProgressTrend('subject', subject, filters) : Promise.resolve(null),
      }
    }
    const id = studentId as number
    return {
      summary: apiClient.parentProgressSummary(id, filters),
      subjects: apiClient.parentSubjectPerformance(id, filters),
      strands: apiClient.parentStrandPerformance(id, filters),
      history: apiClient.parentProgressHistory(id, filters),
      trend: subject ? apiClient.parentProgressTrend(id, 'subject', subject, filters) : Promise.resolve(null),
    }
  }, [role, studentId, subject])

  const load = useCallback(async () => {
    if (!ready) {
      setLoading(false)
      return
    }
    const version = ++requestVersion.current
    setLoading(true)
    setError('')
    setSummary(null)
    setSubjects([])
    setStrands([])
    setHistory({ items: [], next_cursor: null })
    setTrend(null)
    try {
      const filters = periodFilters(period, subject)
      const calls = endpoints(filters)
      const [nextSummary, nextSubjects, nextStrands, nextHistory, nextTrend] = await Promise.all([
        calls.summary, calls.subjects, calls.strands, calls.history, calls.trend,
      ])
      if (version !== requestVersion.current) return
      setSummary(nextSummary)
      setSubjects(nextSubjects.items)
      setStrands(nextStrands.items)
      setHistory(nextHistory)
      setTrend(nextTrend)
    } catch (caught) {
      if (version === requestVersion.current) setError(progressError(caught))
    } finally {
      if (version === requestVersion.current) setLoading(false)
    }
  }, [endpoints, period, ready, subject])

  useEffect(() => {
    void load()
    return () => { requestVersion.current += 1 }
  }, [load])

  const loadMore = useCallback(async () => {
    if (!history.next_cursor || !ready) return
    const cursor = history.next_cursor
    setLoadingMore(true)
    try {
      const filters = periodFilters(period, subject)
      const next = role === 'learner'
        ? await apiClient.learnerProgressHistory(filters, cursor)
        : await apiClient.parentProgressHistory(studentId as number, filters, cursor)
      setHistory((current) => ({ items: [...current.items, ...next.items], next_cursor: next.next_cursor }))
    } catch (caught) {
      setError(progressError(caught))
    } finally {
      setLoadingMore(false)
    }
  }, [history.next_cursor, period, ready, role, studentId, subject])

  return { summary, subjects, strands, history, trend, subject, setSubject, period, setPeriod, loading, loadingMore, error, reload: load, loadMore }
}
