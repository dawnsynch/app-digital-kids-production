import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import {
  learnerAssignmentActionLabel,
  learnerAssignmentDate,
  learnerAssignmentError,
  learnerAssignmentRequestId,
  learnerAssignmentStatusLabel,
} from './learnerAssignment'

describe('learner assignment presentation helpers', () => {
  it('maps only approved lifecycle labels and actions', () => {
    expect(learnerAssignmentStatusLabel('assigned')).toBe('Ready to start')
    expect(learnerAssignmentStatusLabel('completed')).toBe('Feedback available')
    expect(learnerAssignmentActionLabel('view_submission')).toBe('View Submission')
    expect(learnerAssignmentActionLabel(null)).toBe('View Assignment')
  })

  it('creates valid unique start request identifiers', () => {
    vi.stubGlobal('crypto', { randomUUID: vi.fn().mockReturnValueOnce('11111111-2222-3333-4444-555555555555').mockReturnValueOnce('aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee') })
    expect(learnerAssignmentRequestId()).toBe('start_11111111222233334444555555555555')
    expect(learnerAssignmentRequestId()).not.toBe('start_11111111222233334444555555555555')
    vi.unstubAllGlobals()
  })

  it('formats Nairobi dates and safe status-specific errors', () => {
    expect(learnerAssignmentDate(null)).toBe('No due date')
    expect(learnerAssignmentDate('2026-11-20T09:00:00Z')).toContain('Africa/Nairobi')
    expect(learnerAssignmentError(new ApiError('hidden', 404))).toBe('This assignment is not available.')
    expect(learnerAssignmentError(new ApiError('provider detail', 503))).not.toContain('provider')
  })
})
