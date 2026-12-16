import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, apiClient } from '../api/client'
import type { ParentDashboardResponse } from '../api/types'

function dashboardError(error: unknown) {
  if (error instanceof ApiError && error.status === 401) return 'Your parent session expired. Please sign in again.'
  if (error instanceof ApiError && (error.status === 403 || error.status === 404)) return 'This learner is not available to your account.'
  return 'The parent dashboard could not be loaded. Check your connection and try again.'
}

export function useParentDashboard() {
  const [dashboard, setDashboard] = useState<ParentDashboardResponse | null>(null)
  const [selectedId, setSelectedId] = useState<number | undefined>()
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const requestVersion = useRef(0)

  const load = useCallback(async (studentId = selectedId) => {
    const version = ++requestVersion.current
    setLoading(true)
    setError('')
    setDashboard((current) => current ? {
      ...current,
      selected_learner: studentId ? current.learners.find((learner) => learner.id === studentId) ?? null : current.selected_learner,
      progress: null,
      recent_released: [],
      review_counts: { submitted: 0, marking: 0, marking_failed: 0, needs_review: 0, marked: 0 },
      review_queue: { items: [], next_cursor: null },
    } : null)
    try {
      const next = await apiClient.parentDashboard({ studentId, reviewLimit: 5, recentLimit: 5 })
      if (version !== requestVersion.current) return
      setDashboard(next)
      setSelectedId(next.selected_learner?.id)
    } catch (caught) {
      if (version === requestVersion.current) setError(dashboardError(caught))
    } finally {
      if (version === requestVersion.current) setLoading(false)
    }
  }, [selectedId])

  useEffect(() => {
    void load()
    return () => { requestVersion.current += 1 }
    // Initial identity-scoped load only; learner switches call load explicitly.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const selectLearner = useCallback((studentId: number) => {
    setSelectedId(studentId)
    void load(studentId)
  }, [load])

  const loadMore = useCallback(async () => {
    const cursor = dashboard?.review_queue.next_cursor
    const studentId = dashboard?.selected_learner?.id
    if (!cursor || !studentId) return
    const version = requestVersion.current
    setLoadingMore(true)
    try {
      const next = await apiClient.parentDashboard({ studentId, reviewCursor: cursor, reviewLimit: 5, recentLimit: 5 })
      if (version !== requestVersion.current) return
      setDashboard((current) => current ? {
        ...next,
        review_queue: {
          items: [...current.review_queue.items, ...next.review_queue.items],
          next_cursor: next.review_queue.next_cursor,
        },
      } : next)
    } catch (caught) {
      if (version === requestVersion.current) setError(dashboardError(caught))
    } finally {
      if (version === requestVersion.current) setLoadingMore(false)
    }
  }, [dashboard])

  return { dashboard, loading, loadingMore, error, selectLearner, reload: load, loadMore }
}
