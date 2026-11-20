import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import type { AssignmentDetail } from '../api/types'
import { assignmentDate, assignmentError, assignmentRequestId, editableFields, utcToLocalInput } from './assignment'

const assignment = (status: AssignmentDetail['status'], actions: AssignmentDetail['allowed_actions']): AssignmentDetail => ({
  id: 1, student_id: 2, learner_name: 'Amina', title: 'Fractions', grade: 5, term: 1,
  subject: 'Mathematics', strand: 'Fractions', difficulty: 'Medium', question_count: 5,
  status, due_at: null, is_overdue: false, is_late_submission: false, assessment_id: null,
  assessment_status: null, version: 1, published_at: null, started_at: null, submitted_at: null,
  completed_at: null, cancelled_at: null, created_at: '2026-11-17T10:00:00Z', updated_at: '2026-11-17T10:00:00Z',
  instructions: null, allowed_actions: actions, linked_assessment: null,
})

describe('assignment helpers', () => {
  it('keeps one valid request id per generated semantic action', () => {
    vi.spyOn(crypto, 'randomUUID').mockReturnValue('11111111-2222-4333-8444-555555555555')
    expect(assignmentRequestId('publish')).toBe('publish_11111111222243338444555555555555')
  })

  it('derives lifecycle editing restrictions from status and allowed actions', () => {
    expect(editableFields(assignment('draft', ['edit', 'publish']))).toEqual({ configuration: true, title: true, instructions: true, due: true })
    expect(editableFields(assignment('assigned', ['edit', 'cancel']))).toEqual({ configuration: false, title: true, instructions: true, due: true })
    expect(editableFields(assignment('started', ['edit']))).toEqual({ configuration: false, title: false, instructions: true, due: true })
    expect(editableFields(assignment('submitted', ['review_assessment']))).toEqual({ configuration: false, title: false, instructions: false, due: false })
  })

  it('formats exact Nairobi wall time and safe conflict/rate-limit feedback', () => {
    expect(utcToLocalInput('2030-01-02T09:30:00Z', 'Africa/Nairobi')).toBe('2030-01-02T12:30')
    expect(assignmentDate('2030-01-02T09:30:00Z')).toContain('2 Jan 2030')
    expect(assignmentDate('2030-01-02T09:30:00Z')).toContain('Africa/Nairobi')
    expect(assignmentError(new ApiError('conflict', 409), 'fallback')).toMatch(/Reload the latest/i)
    expect(assignmentError(new ApiError('limited', 429, undefined, 30), 'fallback')).toContain('30 seconds')
  })
})
