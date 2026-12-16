import { ApiError } from '../api/client'
import type { BibleLearningLibraryItem, LearningLibraryAction, LearningLibraryStatus } from '../api/types'

export type BibleGenerationState =
  | 'ready'
  | 'generating'
  | 'rejected'
  | 'quota'
  | 'provider'
  | 'session'
  | 'validation'
  | 'uncertain'

export function bibleLearningError(error: unknown): { state: BibleGenerationState; message: string } {
  if (!(error instanceof ApiError)) {
    return {
      state: 'uncertain',
      message: 'We could not confirm whether the lesson was created. Check My Bible Learning, then retry the same request if needed.',
    }
  }
  if (error.status === 401) return { state: 'session', message: 'Your learner session has expired. Please sign in again.' }
  if (error.status === 429) return { state: 'quota', message: 'You have reached the Bible Learning generation limit. Please try again later.' }
  if (error.status === 409) return { state: 'rejected', message: error.message || 'This lesson request is already being prepared. Please retry shortly.' }
  if (error.status === 400 || error.status === 422) return { state: 'validation', message: error.message || 'That Bible Learning selection is not available.' }
  if (error.status === 404) return { state: 'rejected', message: 'This Bible lesson is unavailable.' }
  if (error.status >= 500) return { state: 'provider', message: 'Bible Learning is temporarily unavailable. Your request can be retried safely.' }
  return { state: 'rejected', message: error.message || 'Bible Learning could not complete this request.' }
}

export function bibleStatusLabel(status: LearningLibraryStatus) {
  const labels: Record<LearningLibraryStatus, string> = {
    ready: 'Quiz ready', submitted: 'Answers submitted', marking: 'Being marked', marking_failed: 'Marking needs retry',
    needs_review: 'Parent review needed', marked: 'Awaiting release', released: 'Feedback released',
  }
  return labels[status]
}

export function bibleActionLabel(action: LearningLibraryAction) {
  const labels: Record<LearningLibraryAction, string> = {
    open_lesson: 'Open Lesson', resume_practice: 'Continue Quiz', view_submission: 'View Submission', view_feedback: 'View Feedback',
  }
  return labels[action]
}

export function biblePrimaryAction(item: BibleLearningLibraryItem) {
  return item.allowed_actions.find((action) => action !== 'open_lesson')
}

export function bibleLearningDate(value: string) {
  return new Intl.DateTimeFormat('en-KE', {
    timeZone: 'Africa/Nairobi', dateStyle: 'medium', timeStyle: 'short',
  }).format(new Date(value))
}
