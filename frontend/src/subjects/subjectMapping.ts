const SUBJECT_ID_CANDIDATES: Record<string, readonly string[]> = {
  mathematics: ['Mathematics'],
  english: ['English'],
  kiswahili: ['Kiswahili'],
  science: ['Science and Technology', 'Integrated Science'],
  'social-studies': ['Social Studies'],
  agriculture: ['Agriculture and Nutrition'],
  'creative-arts': ['Creative Arts', 'Creative Arts and Sports'],
  'religious-education': ['CRE'],
}

export type SubjectResolution = { subject: string; error: null } | { subject: ''; error: string }

export function resolvePracticeSubject(
  subjectId: string | null,
  legacySubject: string | null,
  availableSubjects: readonly string[],
): SubjectResolution {
  if (subjectId) {
    const candidates = SUBJECT_ID_CANDIDATES[subjectId]
    if (!candidates) return { subject: '', error: 'This subject link is not supported.' }
    const subject = candidates.find((candidate) => availableSubjects.includes(candidate))
    return subject
      ? { subject, error: null }
      : { subject: '', error: 'This subject is not available for your verified grade.' }
  }
  if (legacySubject) {
    return availableSubjects.includes(legacySubject)
      ? { subject: legacySubject, error: null }
      : { subject: '', error: 'This subject is not available for your verified grade.' }
  }
  return availableSubjects[0]
    ? { subject: availableSubjects[0], error: null }
    : { subject: '', error: 'No practice subjects are available for your grade.' }
}
