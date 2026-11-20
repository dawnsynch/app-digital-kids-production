import { ApiError } from '../api/client'
import type { AssignmentDetail, AssignmentStatus } from '../api/types'

export const ASSIGNMENT_STATUSES: AssignmentStatus[] = [
  'draft', 'assigned', 'started', 'submitted', 'completed', 'cancelled',
]

export function assignmentRequestId(prefix: 'create' | 'publish' | 'cancel') {
  return `${prefix}_${crypto.randomUUID().replace(/-/g, '')}`
}

export function assignmentStatusLabel(status: AssignmentStatus) {
  return status === 'assigned' ? 'Published' : status.charAt(0).toUpperCase() + status.slice(1)
}

export function assignmentDate(value: string | null, timeZone = 'Africa/Nairobi') {
  if (!value) return 'Not set'
  const formatted = new Intl.DateTimeFormat('en-KE', {
    timeZone,
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
  return `${formatted} (${timeZone})`
}

export function utcToLocalInput(value: string | null, timeZone: string) {
  if (!value) return ''
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(new Date(value))
  const part = (type: Intl.DateTimeFormatPartTypes) => parts.find((item) => item.type === type)?.value || ''
  return `${part('year')}-${part('month')}-${part('day')}T${part('hour')}:${part('minute')}`
}

export function assignmentError(error: unknown, fallback: string) {
  if (!(error instanceof ApiError)) return 'The assignment service could not be reached. Check your connection and try again.'
  if (error.status === 400 || error.status === 422) return error.message || 'Check the assignment information and try again.'
  if (error.status === 403) return 'This account cannot manage parent assignments.'
  if (error.status === 404) return 'This assignment or learner is not available to your parent account.'
  if (error.status === 409) return 'This assignment changed or the action is no longer allowed. Reload the latest version before continuing.'
  if (error.status === 429) return `Question generation is temporarily limited.${error.retryAfterSeconds ? ` Try again in ${error.retryAfterSeconds} seconds.` : ' Please try again later.'}`
  if (error.status === 503) return error.message || 'Questions could not be generated safely. The draft is still available.'
  return fallback
}

export function editableFields(assignment: AssignmentDetail) {
  return {
    configuration: assignment.status === 'draft' && assignment.allowed_actions.includes('edit'),
    title: ['draft', 'assigned'].includes(assignment.status) && assignment.allowed_actions.includes('edit'),
    instructions: ['draft', 'assigned', 'started'].includes(assignment.status) && assignment.allowed_actions.includes('edit'),
    due: ['draft', 'assigned', 'started'].includes(assignment.status) && assignment.allowed_actions.includes('edit'),
  }
}
