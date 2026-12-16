import { ApiError } from '../api/client'
import type { LearningLibraryAction, LearningLibraryStatus } from '../api/types'

export const LEARNING_LIBRARY_STATUSES: LearningLibraryStatus[] = [
  'ready', 'submitted', 'marking', 'marking_failed', 'needs_review', 'marked', 'released',
]

export function learningLibraryStatusLabel(status: LearningLibraryStatus) {
  if (status === 'ready') return 'Ready to Practice'
  if (status === 'submitted') return 'Submitted — Awaiting Review'
  if (status === 'marked') return 'Awaiting Release'
  if (status === 'released') return 'Feedback Available'
  return 'Awaiting Review'
}

export function learningLibraryActionLabel(action: LearningLibraryAction) {
  if (action === 'resume_practice') return 'Continue Practice'
  if (action === 'view_submission') return 'View Submitted Assessment'
  if (action === 'view_feedback') return 'View Feedback'
  return 'Open Lesson'
}

export function learningLibraryError(error: unknown) {
  if (error instanceof ApiError && error.status === 401) return 'Your learner session has expired. Please sign in again.'
  if (error instanceof ApiError && error.status === 422) return 'One of the library filters is invalid. Clear the filters and try again.'
  return 'Your learning library could not be loaded. Check your connection and try again.'
}

export function learningLibraryDate(value: string) {
  return new Intl.DateTimeFormat('en-KE', {
    timeZone: 'Africa/Nairobi', dateStyle: 'medium',
  }).format(new Date(value))
}
