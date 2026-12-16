import { describe, expect, it } from 'vitest'
import { resolvePracticeSubject } from './subjectMapping'

describe('resolvePracticeSubject', () => {
  it('maps UI identifiers to authoritative grade-specific backend subjects', () => {
    expect(resolvePracticeSubject('science', null, ['Science and Technology']).subject).toBe('Science and Technology')
    expect(resolvePracticeSubject('science', null, ['Integrated Science']).subject).toBe('Integrated Science')
    expect(resolvePracticeSubject('religious-education', null, ['CRE']).subject).toBe('CRE')
  })

  it('never silently falls back when an explicit subject is invalid', () => {
    expect(resolvePracticeSubject('unknown', null, ['Mathematics'])).toEqual({ subject: '', error: 'This subject link is not supported.' })
    expect(resolvePracticeSubject(null, 'Science & Technology', ['Mathematics', 'Science and Technology']).subject).toBe('')
  })

  it('uses the first backend option only when no subject was requested', () => {
    expect(resolvePracticeSubject(null, null, ['Mathematics', 'English']).subject).toBe('Mathematics')
  })
})
