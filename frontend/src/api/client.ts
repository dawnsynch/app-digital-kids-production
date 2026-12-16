import type {
  AuthToken,
  CodingLesson,
  CodingLessonRequest,
  HealthStatus,
  LearnerAccountCreate,
  LearnerAccessStatus,
  LearnerHandoff,
  LearnerIdentity,
  LearnerAssignmentDetail,
  LearnerAssignmentFilters,
  LearnerAssignmentPage,
  LearnerAssignmentStartResponse,
  LearnerAssessmentListItem,
  LearnerPracticeAssessment,
  LearnerPracticeGenerateRequest,
  LearnerPracticeOptions,
  LearningLesson,
  LearningLibraryFilters,
  LearningLibraryPage,
  LearningPackageGenerateRequest,
  LearnerReleasedFeedback,
  LearnerSubmissionReceipt,
  LoginCredentials,
  ParentRegistration,
  ParentSession,
  PrivacyNotice,
  PrivacyRequestRecord,
  PrivacyStatus,
  ConsentPurpose,
  ParentAssessmentDetail,
  ParentAssessmentPage,
  ParentDashboardResponse,
  AssessmentStatusResponse,
  ActivityPage,
  AssignmentCreateRequest,
  AssignmentDetail,
  AssignmentListFilters,
  AssignmentOptions,
  AssignmentPage,
  AssignmentUpdateRequest,
  BibleLearningGenerateRequest,
  BibleLearningLesson,
  BibleLearningLibraryFilters,
  BibleLearningLibraryPage,
  BibleLearningOptions,
  AssessmentHistoryPage,
  PerformanceGroupResponse,
  PerformanceTrendResponse,
  ProgressAnalyticsSummary,
  ProgressFilters,
  ProgressSummary,
  RevisionAnswer,
  RevisionAssessment,
  RevisionGenerateRequest,
  RevisionOptions,
  RevisionResult,
  SpiritualLesson,
  SpiritualLessonRequest,
  Student,
  StudentCreate,
  StudentUpdate,
  User,
  AdminAIUsage,
  AdminAuditPage,
  AdminDashboard,
  AdminLearner,
  AdminPage,
  AdminParent,
  AdminSettings,
  AdminSystemHealth,
  ParentAISettings,
  ParentAIUsage,
  LearnerAISettings,
} from './types'

type RequestOptions = Omit<RequestInit, 'body'> & { body?: unknown }

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly details?: unknown,
    readonly retryAfterSeconds?: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

export class ApiClient {
  private accessToken: string | null = null
  private authenticationFailureHandler: (() => void) | null = null

  constructor(private readonly baseUrl: string) {}

  setAccessToken(token: string | null) {
    this.accessToken = token
  }

  setAuthenticationFailureHandler(handler: (() => void) | null) {
    this.authenticationFailureHandler = handler
  }

  private async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const headers = new Headers(options.headers)
    headers.set('Accept', 'application/json')
    if (options.body !== undefined) headers.set('Content-Type', 'application/json')
    if (this.accessToken) headers.set('Authorization', `Bearer ${this.accessToken}`)

    const response = await fetch(`${this.baseUrl}${path}`, {
      ...options,
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    })
    const payload: unknown = response.status === 204 ? null : await response.json()
    if (!response.ok) {
      const detail = typeof payload === 'object' && payload && 'detail' in payload
        ? (payload as { detail?: unknown }).detail
        : payload
      if (response.status === 401 && this.accessToken) this.authenticationFailureHandler?.()
      const validationMessage = Array.isArray(detail)
        ? detail.find((item): item is { msg: string } => Boolean(item && typeof item === 'object' && 'msg' in item && typeof item.msg === 'string'))?.msg
        : undefined
      const structuredMessage = typeof detail === 'object' && detail && 'message' in detail && typeof detail.message === 'string'
        ? detail.message : undefined
      throw new ApiError(
        typeof detail === 'string' ? detail : structuredMessage || validationMessage || response.statusText || 'Request failed',
        response.status,
        detail,
        Number(response.headers.get('Retry-After')) || undefined,
      )
    }
    return payload as T
  }

  health = () => this.request<HealthStatus>('/health')
  registerParent = (payload: ParentRegistration) => this.request<AuthToken>('/auth/register-parent', { method: 'POST', body: payload })
  login = (payload: LoginCredentials) => this.request<AuthToken>('/auth/login', { method: 'POST', body: payload })
  currentUser = () => this.request<User>('/auth/me')
  parentLogout = () => this.request<null>('/auth/logout', { method: 'POST' })
  parentSessions = () => this.request<ParentSession[]>('/auth/sessions')
  revokeParentSession = (sessionId: string, parentPassword: string) =>
    this.request<null>(`/auth/sessions/${sessionId}/revoke`, { method: 'POST', body: { parent_password: parentPassword } })
  revokeAllParentSessions = (parentPassword: string) =>
    this.request<null>('/auth/sessions/actions/revoke-all', { method: 'POST', body: { parent_password: parentPassword } })
  changeParentPassword = (currentPassword: string, newPassword: string) =>
    this.request<null>('/auth/change-password', { method: 'POST', body: { current_password: currentPassword, new_password: newPassword } })
  forgotPassword = (email: string) => this.request<{ message: string }>('/auth/forgot-password', { method: 'POST', body: { email } })
  resetPassword = (token: string, newPassword: string) =>
    this.request<{ message: string }>('/auth/reset-password', { method: 'POST', body: { token, new_password: newPassword } })
  privacyNotice = () => this.request<PrivacyNotice>('/privacy/notice')
  parentPrivacyStatus = () => this.request<PrivacyStatus>('/parent/privacy/status')
  grantGuardianConsent = (payload: { student_id: number; parent_password: string; guardian_declaration: boolean; privacy_notice_version: string; consent_statement_version: string; purposes: ConsentPurpose[] }) =>
    this.request<{ student_id: number; active_purposes: ConsentPurpose[]; verification_status: string }>('/parent/privacy/consents', { method: 'POST', body: payload })
  withdrawGuardianConsent = (studentId: number, parentPassword: string, purposes: ConsentPurpose[]) =>
    this.request<{ student_id: number; active_purposes: ConsentPurpose[] }>('/parent/privacy/consents/withdraw', { method: 'POST', body: { student_id: studentId, parent_password: parentPassword, purposes } })
  createPrivacyRequest = (studentId: number, requestType: 'learner_export' | 'learner_deletion', parentPassword: string) =>
    this.request<PrivacyRequestRecord>('/parent/privacy/requests', { method: 'POST', body: { student_id: studentId, request_type: requestType, parent_password: parentPassword } })
  privacyRequests = () => this.request<PrivacyRequestRecord[]>('/parent/privacy/requests')
  learnerDataExport = (requestId: number) => this.request<Record<string, unknown>>(`/parent/privacy/requests/${requestId}/export`)
  listStudents = () => this.request<Student[]>('/students')
  createStudent = (payload: StudentCreate) => this.request<Student>('/students', { method: 'POST', body: payload })
  getStudent = (studentId: number) => this.request<Student>(`/students/${studentId}`)
  updateStudent = (studentId: number, payload: StudentUpdate) =>
    this.request<Student>(`/students/${studentId}`, { method: 'PATCH', body: payload })
  createLearnerAccount = (studentId: number, payload: LearnerAccountCreate) =>
    this.request<User>(`/students/${studentId}/learner-account`, { method: 'POST', body: payload })
  learnerAccessStatus = (studentId: number) => this.request<LearnerAccessStatus>(`/students/${studentId}/learner-access`)
  configureLearnerPin = (studentId: number, parentPassword: string, pin: string) =>
    this.request<LearnerAccessStatus>(`/students/${studentId}/learner-pin`, { method: 'POST', body: { parent_password: parentPassword, pin } })
  disableLearnerPin = (studentId: number, parentPassword: string) =>
    this.request<LearnerAccessStatus>(`/students/${studentId}/learner-pin/disable`, { method: 'POST', body: { parent_password: parentPassword } })
  rotateLearnerLoginId = (studentId: number, parentPassword: string) =>
    this.request<LearnerAccessStatus>(`/students/${studentId}/learner-login-id/rotate`, { method: 'POST', body: { parent_password: parentPassword } })
  setIndependentLearnerAccess = (studentId: number, parentPassword: string, enabled: boolean) =>
    this.request<LearnerAccessStatus>(`/students/${studentId}/learner-independent-access`, { method: 'POST', body: { parent_password: parentPassword, enabled } })
  revokeLearnerSessions = (studentId: number, parentPassword: string) =>
    this.request<LearnerAccessStatus>(`/students/${studentId}/learner-sessions/revoke`, { method: 'POST', body: { parent_password: parentPassword } })
  createLearnerHandoff = (studentId: number) => this.request<LearnerHandoff>(`/students/${studentId}/learner-handoff`, { method: 'POST' })
  redeemLearnerHandoff = (challenge: string, pin: string) =>
    this.request<AuthToken>('/auth/learner/redeem', { method: 'POST', body: { challenge, pin } })
  learnerLogin = (loginId: string, pin: string) =>
    this.request<AuthToken>('/auth/learner/login', { method: 'POST', body: { login_id: loginId, pin } })
  learnerIdentity = () => this.request<LearnerIdentity>('/auth/learner/me')
  learnerLogout = () => this.request<null>('/auth/learner/logout', { method: 'POST' })
  learnerPracticeOptions = () => this.request<LearnerPracticeOptions>('/revision/learner/options')
  bibleLearningOptions = (signal?: AbortSignal) =>
    this.request<BibleLearningOptions>('/bible-learning/learner/options', { signal })
  generateBibleLearningLesson = (payload: BibleLearningGenerateRequest) =>
    this.request<BibleLearningLesson>('/bible-learning/learner/lessons', { method: 'POST', body: payload })
  bibleLearningLesson = (assessmentId: number, signal?: AbortSignal) =>
    this.request<BibleLearningLesson>(`/bible-learning/learner/lessons/${assessmentId}`, { signal })
  bibleLearningLibrary = (filters: BibleLearningLibraryFilters = {}, signal?: AbortSignal) => {
    const query = new URLSearchParams()
    if (filters.categoryId) query.set('category_id', filters.categoryId)
    if (filters.topicId) query.set('topic_id', filters.topicId)
    if (filters.status) query.set('status', filters.status)
    if (filters.cursor) query.set('cursor', filters.cursor)
    if (filters.limit) query.set('limit', String(filters.limit))
    return this.request<BibleLearningLibraryPage>(
      `/bible-learning/learner/lessons${query.size ? `?${query}` : ''}`,
      { signal },
    )
  }
  generateLearnerPractice = (payload: LearnerPracticeGenerateRequest) =>
    this.request<LearnerPracticeAssessment>('/revision/learner/generate', { method: 'POST', body: payload })
  generateLearningLesson = (payload: LearningPackageGenerateRequest) =>
    this.request<LearningLesson>('/revision/learner/lessons', { method: 'POST', body: payload })
  learningLesson = (assessmentId: number) =>
    this.request<LearningLesson>(`/revision/learner/lessons/${assessmentId}`)
  learningLibrary = (filters: LearningLibraryFilters = {}, signal?: AbortSignal) => {
    const query = new URLSearchParams()
    if (filters.subject) query.set('subject', filters.subject)
    if (filters.topic) query.set('topic', filters.topic)
    if (filters.status) query.set('status', filters.status)
    if (filters.order) query.set('order', filters.order)
    if (filters.cursor) query.set('cursor', filters.cursor)
    if (filters.limit) query.set('limit', String(filters.limit))
    return this.request<LearningLibraryPage>(`/revision/learner/lessons${query.size ? `?${query}` : ''}`, { signal })
  }
  learnerPracticeAssessment = (assessmentId: number) =>
    this.request<LearnerPracticeAssessment>(`/revision/learner/${assessmentId}`)
  submitLearnerAssessment = (assessmentId: number, requestId: string, answers: RevisionAnswer[]) =>
    this.request<LearnerSubmissionReceipt>(`/revision/learner/${assessmentId}/submit`, {
      method: 'POST', body: { request_id: requestId, answers },
    })
  learnerSubmissionStatus = (assessmentId: number) =>
    this.request<LearnerSubmissionReceipt>(`/revision/learner/${assessmentId}/submission`)
  learnerReleasedFeedback = (assessmentId: number) =>
    this.request<LearnerReleasedFeedback>(`/revision/learner/${assessmentId}/feedback`)
  learnerAssessments = () => this.request<LearnerAssessmentListItem[]>('/revision/learner/assessments')
  learnerAssignments = (filters: LearnerAssignmentFilters = {}, signal?: AbortSignal) => {
    const query = new URLSearchParams()
    if (filters.status) query.set('status', filters.status)
    if (filters.subject) query.set('subject', filters.subject)
    if (filters.due) query.set('due', filters.due)
    if (filters.cursor) query.set('cursor', filters.cursor)
    if (filters.limit) query.set('limit', String(filters.limit))
    return this.request<LearnerAssignmentPage>(`/learner/assignments${query.size ? `?${query}` : ''}`, { signal })
  }
  learnerAssignment = (assignmentId: number, signal?: AbortSignal) =>
    this.request<LearnerAssignmentDetail>(`/learner/assignments/${assignmentId}`, { signal })
  startLearnerAssignment = (assignmentId: number, requestId: string) =>
    this.request<LearnerAssignmentStartResponse>(`/learner/assignments/${assignmentId}/start`, {
      method: 'POST', body: { request_id: requestId },
    })
  parentAssessments = (filters: { studentId?: number; status?: string; cursor?: string; limit?: number } = {}) => {
    const query = new URLSearchParams()
    if (filters.studentId) query.set('student_id', String(filters.studentId))
    if (filters.status) query.set('status', filters.status)
    if (filters.cursor) query.set('cursor', filters.cursor)
    if (filters.limit) query.set('limit', String(filters.limit))
    const suffix = query.size ? `?${query}` : ''
    return this.request<ParentAssessmentPage>(`/revision/parent/assessments/page${suffix}`)
  }
  parentDashboard = (options: { studentId?: number; reviewCursor?: string; reviewLimit?: number; recentLimit?: number } = {}) => {
    const query = new URLSearchParams()
    if (options.studentId) query.set('student_id', String(options.studentId))
    if (options.reviewCursor) query.set('review_cursor', options.reviewCursor)
    if (options.reviewLimit) query.set('review_limit', String(options.reviewLimit))
    if (options.recentLimit) query.set('recent_limit', String(options.recentLimit))
    return this.request<ParentDashboardResponse>(`/parent/dashboard${query.size ? `?${query}` : ''}`)
  }
  parentAISettings = () => this.request<ParentAISettings>('/parent/ai/settings')
  updateHouseholdAISettings = (payload: { expected_version: number; daily_generation_limit: number; daily_cost_ceiling_usd: string | null; reason: string }) =>
    this.request<ParentAISettings['household']>('/parent/ai/settings/household', { method: 'PATCH', body: payload })
  updateLearnerAISettings = (studentId: number, payload: { expected_version: number; daily_academic_lesson_limit: number; daily_practice_limit: number; max_practice_questions: number; allow_self_directed_generation: boolean; allow_bible_generation: boolean; reason: string }) =>
    this.request<LearnerAISettings>(`/parent/ai/settings/learners/${studentId}`, { method: 'PATCH', body: payload })
  resetLearnerAISettings = (studentId: number, expectedVersion: number) =>
    this.request<LearnerAISettings>(`/parent/ai/settings/learners/${studentId}/reset?expected_version=${expectedVersion}`, { method: 'POST' })
  parentAIUsage = (period: 'today' | '7d' | '30d' = 'today', cursor?: number) =>
    this.request<ParentAIUsage>(`/parent/ai/usage?period=${period}${cursor ? `&cursor=${cursor}` : ''}`)
  parentAssessment = (assessmentId: number) =>
    this.request<ParentAssessmentDetail>(`/revision/parent/assessments/${assessmentId}`)
  parentAssignmentOptions = (studentId: number, signal?: AbortSignal) =>
    this.request<AssignmentOptions>(`/parent/assignments/options?student_id=${studentId}`, { signal })
  parentAssignments = (filters: AssignmentListFilters = {}, signal?: AbortSignal) => {
    const query = new URLSearchParams()
    if (filters.studentId) query.set('student_id', String(filters.studentId))
    if (filters.status) query.set('status', filters.status)
    if (filters.subject) query.set('subject', filters.subject)
    if (filters.due) query.set('due', filters.due)
    if (filters.cursor) query.set('cursor', filters.cursor)
    if (filters.limit) query.set('limit', String(filters.limit))
    return this.request<AssignmentPage>(`/parent/assignments${query.size ? `?${query}` : ''}`, { signal })
  }
  parentAssignment = (assignmentId: number, signal?: AbortSignal) =>
    this.request<AssignmentDetail>(`/parent/assignments/${assignmentId}`, { signal })
  createParentAssignment = (payload: AssignmentCreateRequest) =>
    this.request<AssignmentDetail>('/parent/assignments', { method: 'POST', body: payload })
  updateParentAssignment = (assignmentId: number, payload: AssignmentUpdateRequest) =>
    this.request<AssignmentDetail>(`/parent/assignments/${assignmentId}`, { method: 'PATCH', body: payload })
  publishParentAssignment = (assignmentId: number, requestId: string, expectedVersion: number) =>
    this.request<AssignmentDetail>(`/parent/assignments/${assignmentId}/publish`, {
      method: 'POST', body: { request_id: requestId, expected_version: expectedVersion },
    })
  cancelParentAssignment = (assignmentId: number, requestId: string, expectedVersion: number, reason?: string) =>
    this.request<AssignmentDetail>(`/parent/assignments/${assignmentId}/cancel`, {
      method: 'POST', body: { request_id: requestId, expected_version: expectedVersion, ...(reason ? { reason } : {}) },
    })
  markParentAssessment = (assessmentId: number, requestId: string) =>
    this.request<ParentAssessmentDetail>(`/revision/parent/assessments/${assessmentId}/mark`, { method: 'POST', body: { request_id: requestId } })
  reviewParentAssessment = (assessmentId: number, requestId: string) =>
    this.request<AssessmentStatusResponse>(`/revision/parent/assessments/${assessmentId}/review`, { method: 'POST', body: { request_id: requestId } })
  releaseParentAssessment = (assessmentId: number, requestId: string) =>
    this.request<AssessmentStatusResponse>(`/revision/parent/assessments/${assessmentId}/release`, { method: 'POST', body: { request_id: requestId } })
  revisionOptions = () => this.request<RevisionOptions>('/revision/options')
  generateRevision = (payload: RevisionGenerateRequest) => this.request<RevisionAssessment>('/revision/generate', { method: 'POST', body: payload })
  saveRevisionAnswers = (assessmentId: number, answers: RevisionAnswer[]) =>
    this.request<{ assessment_id: number; answers_count: number; message: string }>('/revision/answers', {
      method: 'POST',
      body: { assessment_id: assessmentId, answers },
    })
  markRevision = (assessmentId: number, answers: RevisionAnswer[]) =>
    this.request<RevisionResult>('/revision/submit', { method: 'POST', body: { assessment_id: assessmentId, answers } })
  codingLesson = (payload: CodingLessonRequest) => this.request<CodingLesson>('/learning/coding', { method: 'POST', body: payload })
  spiritualLesson = (payload: SpiritualLessonRequest) => this.request<SpiritualLesson>('/learning/spiritual', { method: 'POST', body: payload })
  studentProgress = (studentId: number) => this.request<ProgressSummary>(`/progress/student/${studentId}`)

  private progressQuery(filters: ProgressFilters = {}, extra: Record<string, string | number | undefined> = {}) {
    const query = new URLSearchParams()
    if (filters.releasedFrom) query.set('released_from', filters.releasedFrom)
    if (filters.releasedTo) query.set('released_to', filters.releasedTo)
    if (filters.subject) query.set('subject', filters.subject)
    if (filters.strand) query.set('strand', filters.strand)
    if (filters.grade) query.set('grade', String(filters.grade))
    if (filters.term) query.set('term', String(filters.term))
    Object.entries(extra).forEach(([key, value]) => { if (value !== undefined) query.set(key, String(value)) })
    return query.size ? `?${query}` : ''
  }

  learnerProgressSummary = (filters: ProgressFilters = {}) =>
    this.request<ProgressAnalyticsSummary>(`/progress/learner/summary${this.progressQuery(filters)}`)
  learnerProgressHistory = (filters: ProgressFilters = {}, cursor?: string, limit = 10) =>
    this.request<AssessmentHistoryPage>(`/progress/learner/assessments${this.progressQuery(filters, { cursor, limit })}`)
  learnerSubjectPerformance = (filters: ProgressFilters = {}) =>
    this.request<PerformanceGroupResponse>(`/progress/learner/subjects${this.progressQuery(filters)}`)
  learnerStrandPerformance = (filters: ProgressFilters = {}) =>
    this.request<PerformanceGroupResponse>(`/progress/learner/strands${this.progressQuery(filters)}`)
  learnerProgressTrend = (dimension: 'subject' | 'strand', key: string, filters: ProgressFilters = {}) =>
    this.request<PerformanceTrendResponse>(`/progress/learner/trend${this.progressQuery(filters, { dimension, key })}`)
  learnerProgressActivity = (filters: ProgressFilters = {}, cursor?: string, limit = 10) =>
    this.request<ActivityPage>(`/progress/learner/activity${this.progressQuery(filters, { cursor, limit })}`)

  parentProgressSummary = (studentId: number, filters: ProgressFilters = {}) =>
    this.request<ProgressAnalyticsSummary>(`/progress/parent/learners/${studentId}/summary${this.progressQuery(filters)}`)
  parentProgressHistory = (studentId: number, filters: ProgressFilters = {}, cursor?: string, limit = 10) =>
    this.request<AssessmentHistoryPage>(`/progress/parent/learners/${studentId}/assessments${this.progressQuery(filters, { cursor, limit })}`)
  parentSubjectPerformance = (studentId: number, filters: ProgressFilters = {}) =>
    this.request<PerformanceGroupResponse>(`/progress/parent/learners/${studentId}/subjects${this.progressQuery(filters)}`)
  parentStrandPerformance = (studentId: number, filters: ProgressFilters = {}) =>
    this.request<PerformanceGroupResponse>(`/progress/parent/learners/${studentId}/strands${this.progressQuery(filters)}`)
  parentProgressTrend = (studentId: number, dimension: 'subject' | 'strand', key: string, filters: ProgressFilters = {}) =>
    this.request<PerformanceTrendResponse>(`/progress/parent/learners/${studentId}/trend${this.progressQuery(filters, { dimension, key })}`)
  parentProgressActivity = (studentId: number, filters: ProgressFilters = {}, cursor?: string, limit = 10) =>
    this.request<ActivityPage>(`/progress/parent/learners/${studentId}/activity${this.progressQuery(filters, { cursor, limit })}`)

  adminDashboard = (period: 'today' | '7d' | '30d' = '7d') =>
    this.request<AdminDashboard>(`/admin/dashboard?period=${period}`)
  adminParents = (search = '', cursor?: number) => {
    const query = new URLSearchParams({ limit: '20' })
    if (search) query.set('search', search)
    if (cursor) query.set('cursor', String(cursor))
    return this.request<AdminPage<AdminParent>>(`/admin/parents?${query}`)
  }
  adminLearners = (search = '', cursor?: number) => {
    const query = new URLSearchParams({ limit: '20' })
    if (search) query.set('search', search)
    if (cursor) query.set('cursor', String(cursor))
    return this.request<AdminPage<AdminLearner>>(`/admin/learners?${query}`)
  }
  changeAdminParentStatus = (parentId: number, action: 'suspend' | 'reactivate', expectedVersion: number, reason: string) =>
    this.request<AdminParent>(`/admin/parents/${parentId}/${action}`, { method: 'POST', body: { expected_version: expectedVersion, reason, confirm: true } })
  changeAdminLearnerStatus = (studentId: number, action: 'suspend' | 'reactivate', expectedVersion: number, reason: string) =>
    this.request<AdminLearner>(`/admin/learners/${studentId}/${action}`, { method: 'POST', body: { expected_version: expectedVersion, reason, confirm: true } })
  adminSettings = () => this.request<AdminSettings>('/admin/settings')
  updateAdminSettings = (payload: Record<string, unknown>) => this.request<AdminSettings>('/admin/settings', { method: 'PATCH', body: payload })
  adminAIUsage = () => this.request<AdminAIUsage>('/admin/ai-usage')
  adminAudit = (eventType = '') => this.request<AdminAuditPage>(`/admin/audit${eventType ? `?event_type=${encodeURIComponent(eventType)}` : ''}`)
  adminSystemHealth = () => this.request<AdminSystemHealth>('/admin/system/health')
}

const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || '/api'

export const apiClient = new ApiClient(configuredBaseUrl)
