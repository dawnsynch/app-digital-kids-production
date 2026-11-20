import { ApiError } from '../api/client'
import type { LearnerAssignmentAction, LearnerAssignmentStatus } from '../api/types'

export const LEARNER_ASSIGNMENT_STATUSES: LearnerAssignmentStatus[] = [
  'assigned', 'started', 'submitted', 'completed', 'cancelled',
]

export function learnerAssignmentRequestId() {
  return `start_${crypto.randomUUID().replace(/-/g, '')}`
}
export function learnerAssignmentStatusLabel(status: LearnerAssignmentStatus) {
  const labels: Record<LearnerAssignmentStatus, string> = {
    assigned: 'Ready to start',
    started: 'In progress',
    submitted: 'Awaiting parent review',
    completed: 'Feedback available',
    cancelled: 'Cancelled',
  }
  return labels[status]
}

export function learnerAssignmentActionLabel(action: LearnerAssignmentAction | null) {
  if (action === 'start') return 'Start Assignment'
  if (action === 'continue') return 'Continue Assignment'
  if (action === 'view_submission') return 'View Submission'
  if (action === 'view_feedback') return 'View Feedback'
  return 'View Assignment'
}

export function learnerAssignmentDate(value: string | null, timeZone = 'Africa/Nairobi') {
  if (!value) return 'No due date'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Date unavailable'
  return `${new Intl.DateTimeFormat('en-KE', {
    timeZone,
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)} (${timeZone})`
}

export function learnerAssignmentError(error: unknown, fallback = 'Assignments could not be loaded. Please try again.') {
  if (!(error instanceof ApiError)) return 'The assignment service could not be reached. Check your connection and try again.'
  if (error.status === 401) return 'Your learner session has expired. Please sign in again.'
  if (error.status === 403) return 'This area is available only to a verified learner.'
  if (error.status === 404) return 'This assignment is not available.'
  if (error.status === 409) return 'This assignment changed or can no longer be opened. Reload its latest state.'
  if (error.status === 422) return 'The assignment request was not valid. Check the filters and try again.'
  if (error.status === 503) return 'This activity is temporarily unavailable. Please try again later.'
  return fallback
}
