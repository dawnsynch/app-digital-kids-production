import { describe, expect, it } from 'vitest'
import { learningLibraryActionLabel, learningLibraryStatusLabel } from './learningLibrary'

describe('learning library presentation', () => {
  it('derives learner-facing labels without inventing lifecycle states', () => {
    expect(learningLibraryStatusLabel('ready')).toBe('Ready to Practice')
    expect(learningLibraryStatusLabel('submitted')).toBe('Submitted — Awaiting Review')
    expect(learningLibraryStatusLabel('marked')).toBe('Awaiting Release')
    expect(learningLibraryStatusLabel('released')).toBe('Feedback Available')
    expect(learningLibraryActionLabel('resume_practice')).toBe('Continue Practice')
    expect(learningLibraryActionLabel('view_feedback')).toBe('View Feedback')
  })
})
