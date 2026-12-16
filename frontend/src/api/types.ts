export type UserRole = 'parent' | 'learner' | 'admin'

export interface User {
  id: number
  full_name: string
  email: string | null
  username: string | null
  role: UserRole
  parent_id: number | null
  student_id: number | null
  is_active: boolean
  created_at: string
}

export interface AuthToken {
  access_token: string
  token_type: 'bearer'
  user: User
}

export interface ParentSession {
  session_id: string
  created_at: string
  expires_at: string
  last_used_at: string
  device_label: string | null
  current: boolean
}

export type ConsentPurpose = 'learner_profile' | 'academic_learning' | 'learning_history' | 'external_ai' | 'bible_learning'

export interface PrivacyNotice {
  privacy_notice_version: string
  consent_statement_version: string
  title: string
  summary: string
  ai_notice: string
  retention_notice: string
  verification_notice: string
  purposes: ConsentPurpose[]
}

export interface PrivacyStatus {
  verification: null | {
    status: string
    method: string
    assurance_level: string
    independently_verified: boolean
  }
  learners: Array<{ student_id: number; name: string; active_purposes: ConsentPurpose[] }>
  privacy_notice_version: string
  consent_statement_version: string
}

export interface PrivacyRequestRecord {
  id: number
  student_id: number | null
  request_type: 'learner_export' | 'learner_deletion'
  status: string
  restriction_reason: string | null
  requested_at: string
  completed_at: string | null
}

export interface LearnerAccessStatus {
  student_id: number
  pin_configured: boolean
  access_enabled: boolean
  login_id: string | null
  independent_login_enabled: boolean
}

export interface LearnerHandoff {
  challenge: string
  expires_in_seconds: number
  learner: Student
}

export interface LearnerIdentity {
  user: User
  learner: Student
}

export interface ParentRegistration {
  full_name: string
  email: string
  password: string
}

export type LoginCredentials =
  | { email: string; password: string; username?: never }
  | { username: string; password: string; email?: never }

export interface Student {
  id: number
  parent_id: number | null
  name: string
  grade: 5 | 6 | 7
  age_group: string | null
  created_at: string
}

export interface StudentCreate {
  name: string
  grade: 5 | 6 | 7
  age_group?: string
}

export interface StudentUpdate {
  name?: string
  grade?: 5 | 6 | 7
  age_group?: string | null
}

export interface LearnerAccountCreate {
  full_name?: string
  username: string
  password: string
}

export interface HealthStatus {
  status: 'healthy'
  service: string
  ai_mode: 'mock' | 'openai'
  openai_configured: boolean
  openai_model: string
  mock_reason: string | null
}

export interface AdminDashboard {
  period: 'today' | '7d' | '30d'
  period_start: string
  parents_total: number
  parents_active: number
  parents_suspended: number
  learners_total: number
  learners_active: number
  learners_restricted: number
  ai_requests: number
  ai_successful: number
  ai_failed: number
  estimated_cost: string | null
  cost_currency: string | null
  ai_usage_complete: boolean
  effective_live_ai_enabled: boolean
  recent_security_events: number
}

export interface AdminParent {
  id: number
  full_name: string
  email: string | null
  is_active: boolean
  suspended_at: string | null
  suspension_reason: string | null
  status_version: number
  learner_count: number
  consented_learner_count: number
  created_at: string
}

export interface AdminLearner {
  student_id: number
  learner_user_id: number | null
  parent_id: number | null
  parent_name: string | null
  display_name: string
  grade: number
  is_active: boolean
  learning_access_enabled: boolean
  suspended_at: string | null
  suspension_reason: string | null
  status_version: number
  consent_eligible: boolean
  created_at: string
}

export interface AdminPage<T> { items: T[]; next_cursor: number | null }

export interface AdminSettings {
  version: number
  deployment_live_ai_enabled: boolean
  runtime_live_ai_enabled: boolean
  effective_live_ai_enabled: boolean
  allowed_openai_models: string[]
  deployment_allowed_openai_models: string[]
  max_ai_requests_per_learner_per_day: number
  max_ai_requests_per_household_per_day: number
  max_questions_per_request: number
  max_marking_requests_per_hour: number
  max_daily_provider_spend_usd: string | null
  academic_ai_enabled: boolean
  bible_ai_enabled: boolean
  learner_practice_enabled: boolean
  parent_assignment_generation_enabled: boolean
  ai_marking_enabled: boolean
  pricing_version: string
  pricing_currency: string
  input_cost_per_million: string | null
  cached_input_cost_per_million: string | null
  output_cost_per_million: string | null
  updated_at: string
}

export interface AdminAIUsage {
  items: Array<{ id: number; operation_type: string; model: string | null; provider_status: string; input_tokens: number | null; output_tokens: number | null; estimated_cost: string | null; currency: string | null; created_at: string }>
  next_cursor: number | null
  total_requests: number
  successful_requests: number
  failed_requests: number
  input_tokens: number | null
  output_tokens: number | null
  estimated_cost: string | null
  usage_complete: boolean
  by_operation: Array<{ key: string; requests: number; input_tokens: number | null; output_tokens: number | null; estimated_cost: string | null; cost_complete: boolean }>
  by_model: Array<{ key: string; requests: number; input_tokens: number | null; output_tokens: number | null; estimated_cost: string | null; cost_complete: boolean }>
  highest_consuming_households: Array<{ household_reference: number; requests: number; estimated_cost: string | null; cost_complete: boolean }>
  quota_denials: number
  by_learner: Array<{ learner_reference: number; requests: number; estimated_cost: string | null; cost_complete: boolean }>
}

export interface EffectiveAIValues {
  household_daily_limit: number
  learner_daily_limit: number
  academic_lesson_daily_limit: number
  practice_daily_limit: number
  max_practice_questions: number
  allow_self_directed_generation: boolean
  allow_bible_generation: boolean
  household_cost_ceiling_usd: string | null
  global_daily_spend_ceiling_usd: string | null
  reset_at: string
}

export interface AllowanceUsage {
  total_used: number
  lessons_used: number
  practice_used: number
  household_used: number
  learner_remaining: number
  lesson_remaining: number
  practice_remaining: number
  household_remaining: number
  reset_at: string
}

export interface HouseholdAISettings {
  version: number
  daily_generation_limit: number
  daily_cost_ceiling_usd: string | null
  effective_daily_generation_limit: number
  effective_cost_ceiling_usd: string | null
  platform_daily_generation_maximum: number
  platform_daily_spend_ceiling_usd: string | null
}

export interface LearnerAISettings {
  student_id: number
  learner_name: string
  grade: number
  version: number
  daily_academic_lesson_limit: number
  daily_practice_limit: number
  max_practice_questions: number
  allow_self_directed_generation: boolean
  allow_bible_generation: boolean
  effective: EffectiveAIValues
  usage: AllowanceUsage
}

export interface ParentAISettings {
  household: HouseholdAISettings
  learners: LearnerAISettings[]
}

export interface ParentAIUsage {
  period: 'today' | '7d' | '30d'
  period_start: string
  requests: number
  requests_today: number
  estimated_cost_usd: string | null
  cost_complete: boolean
  quota_denials_today: number
  by_learner: Array<{ student_id: number; learner_name: string; requests: number; estimated_cost_usd: string | null; cost_complete: boolean }>
  by_operation: Array<{ operation_type: string; requests: number; estimated_cost_usd: string | null; cost_complete: boolean }>
  recent: Array<{ id: number; operation_type: string; learner_reference: number | null; provider_status: string; input_tokens: number | null; output_tokens: number | null; cached_input_tokens: number | null; estimated_cost_usd: string | null; cost_available: boolean; created_at: string }>
  next_cursor: number | null
}

export interface AdminAuditPage {
  items: Array<{ id: number; event_type: string; outcome: string; actor_reference: number | null; target_reference: number | null; target_type: string | null; description: string; created_at: string }>
  next_cursor: number | null
}

export interface AdminSystemHealth {
  status: 'healthy' | 'degraded' | 'unavailable' | 'unknown'
  api: string
  database: string
  schema_revision: string
  expected_schema_revision: string
  schema_current: boolean
  ai_provider: string
  effective_live_ai_enabled: boolean
  recent_ai_failures: number
  admin_mfa: string
  warnings: string[]
}

export interface RevisionOptions {
  grades: Array<5 | 6 | 7>
  terms: Array<1 | 2 | 3>
  subjects: Record<string, string[]>
  difficulty: Array<'Easy' | 'Medium' | 'Hard'>
}

export interface RevisionGenerateRequest {
  student_id: number
  term: 1 | 2 | 3
  subject: string
  topic: string
  difficulty: 'Easy' | 'Medium' | 'Hard'
  question_count: number
}

export interface RevisionQuestion {
  id: number
  question: string
  expected_answer: string
  marking_guide: string
  marks: number
  skill_tested: string
}

export interface RevisionAssessment {
  assessment_id: number
  student_id: number
  grade: 5 | 6 | 7
  term: 1 | 2 | 3
  subject: string
  topic: string
  difficulty: 'Easy' | 'Medium' | 'Hard'
  questions: RevisionQuestion[]
}

export interface RevisionAnswer {
  question_id: number
  answer: string
}

export interface RevisionResult {
  assessment_id: number
  score: number
  total_marks: number
  percentage: number
  overall_feedback: string
  weak_areas: string[]
  strengths: string[]
  recommendations: string[]
  marked_questions: Array<{
    question_id: number
    question: string
    student_answer: string
    expected_answer: string
    marks_awarded: number
    total_marks: number
    feedback: string
  }>
}

export interface LearnerPracticeOptions {
  learner_name: string
  grade: 5 | 6 | 7
  terms: Array<1 | 2 | 3>
  subjects: CurriculumSubjectOption[]
  difficulty: Array<'Easy' | 'Medium' | 'Hard'>
  question_counts: number[]
}

export interface CurriculumSourceReference {
  title: string
  url: string
  version: string
  verification_date: string
}

export interface CurriculumObjectiveOption {
  id: string
  learning_outcome: string
  source_page: string
  question_formats: string[]
  verification_status: string
  generation_enabled: boolean
}

export interface CurriculumSubStrandOption {
  id: string
  name: string
  verification_status: string
  objectives: CurriculumObjectiveOption[]
}

export interface CurriculumStrandOption {
  id: string
  name: string
  verification_status: string
  source: CurriculumSourceReference | null
  sub_strands: CurriculumSubStrandOption[]
}

export interface CurriculumSubjectOption {
  id: string
  name: string
  official_name: string
  verification_status: string
  generation_mode: string
  source: CurriculumSourceReference
  strands: string[]
  strand_options: CurriculumStrandOption[]
}

export interface LearnerPracticeGenerateRequest {
  request_id: string
  term: 1 | 2 | 3
  subject: string
  strand: string
  difficulty: 'Easy' | 'Medium' | 'Hard'
  question_count: number
}

export type LearningGenerationMode = 'general' | 'cbc_aligned'

export interface LearningPackageGenerateRequest {
  request_id: string
  generation_mode: LearningGenerationMode
  term: 1 | 2 | 3
  subject_id: string
  topic: string
  difficulty: 'Easy' | 'Medium' | 'Hard'
  question_count: number
  learning_objective?: string | null
  strand_id?: string | null
  sub_strand_id?: string | null
  objective_id?: string | null
  language: 'English' | 'Kiswahili'
}

export interface LearningWorkedExample {
  title: string
  problem: string
  steps: string[]
  solution: string
}

export interface LearningLesson {
  assessment_id: number
  generation_mode: LearningGenerationMode
  grade: 5 | 6 | 7
  term: 1 | 2 | 3
  subject_id: string
  subject: string
  topic: string
  difficulty: 'Easy' | 'Medium' | 'Hard'
  lesson_title: string
  objectives: string[]
  explanation: string
  key_concepts: string[]
  worked_examples: LearningWorkedExample[]
  curriculum_provenance: Record<string, unknown> | null
  questions: LearnerPracticeQuestion[]
  practice_path: string
}

export type LearningLibraryAction = 'open_lesson' | 'resume_practice' | 'view_submission' | 'view_feedback'
export type LearningLibraryStatus = LearnerPracticeAssessment['status']

export interface LearningLibraryItem {
  assessment_id: number
  lesson_title: string
  subject_id: string
  subject: string
  topic: string
  grade: 5 | 6 | 7
  difficulty: 'Easy' | 'Medium' | 'Hard'
  generation_mode: LearningGenerationMode
  created_at: string
  assessment_status: LearningLibraryStatus
  practice_status: LearningLibraryStatus
  feedback_available: boolean
  allowed_actions: LearningLibraryAction[]
  lesson_path: string
  practice_path: string
}

export interface LearningLibraryPage {
  items: LearningLibraryItem[]
  next_cursor: string | null
}

export interface LearningLibraryFilters {
  subject?: string
  topic?: string
  status?: LearningLibraryStatus
  order?: 'newest' | 'oldest'
  cursor?: string
  limit?: number
}

export interface BibleLearningTopic {
  id: string
  category_id: string
  title: string
  scripture_references: string[]
  supported_grades: Array<5 | 6 | 7>
  verification_status: string
}

export interface BibleLearningCategory {
  id: string
  name: string
  description: string
  topics: BibleLearningTopic[]
}

export interface BibleLearningOptions {
  learner_name: string
  grade: 5 | 6 | 7
  catalog_version: string
  scripture_text_policy: 'references_and_paraphrases_only'
  categories: BibleLearningCategory[]
  question_counts: [5]
}

export interface BibleLearningGenerateRequest {
  request_id: string
  category_id: string
  topic_id: string
  difficulty: 'Easy' | 'Medium' | 'Hard'
  question_count: 5
}

export interface BibleLearningLesson {
  assessment_id: number
  catalog_version: string
  category_id: string
  category: string
  topic_id: string
  topic: string
  grade: 5 | 6 | 7
  difficulty: 'Easy' | 'Medium' | 'Hard'
  lesson_title: string
  objectives: string[]
  scripture_references: string[]
  scripture_summary: string
  scripture_text_policy: 'references_and_paraphrases_only'
  story_or_explanation: string
  spiritual_lessons: string[]
  practical_examples: string[]
  reflection_questions: string[]
  questions: LearnerPracticeQuestion[]
  quiz_path: string
}

export interface BibleLearningLibraryItem {
  assessment_id: number
  category_id: string
  category: string
  topic_id: string
  topic: string
  lesson_title: string
  scripture_references: string[]
  created_at: string
  assessment_status: LearningLibraryStatus
  allowed_actions: LearningLibraryAction[]
  lesson_path: string
  quiz_path: string
}

export interface BibleLearningLibraryPage {
  items: BibleLearningLibraryItem[]
  next_cursor: string | null
}

export interface BibleLearningLibraryFilters {
  categoryId?: string
  topicId?: string
  status?: LearningLibraryStatus
  cursor?: string
  limit?: number
}

export interface LearnerPracticeQuestion {
  id: number
  question: string
  marks: number
  skill_tested: string
  question_type: string
}

export interface LearnerPracticeAssessment {
  assessment_id: number
  grade: 5 | 6 | 7
  term: 1 | 2 | 3
  subject: string
  strand: string
  difficulty: 'Easy' | 'Medium' | 'Hard'
  status: 'ready' | 'submitted' | 'marking' | 'marking_failed' | 'needs_review' | 'marked' | 'released'
  questions: LearnerPracticeQuestion[]
  answers: RevisionAnswer[] | null
  submitted_at: string | null
}

export interface LearnerSubmissionReceipt {
  assessment_id: number
  status: string
  submission_version: number
  submitted_at: string
  answered_count: number
  unanswered_count: number
  message: string
}

export interface LearnerAssessmentListItem {
  assessment_id: number
  subject: string
  strand: string
  status: string
  submitted_at: string | null
  released_at: string | null
}

export interface ParentAssessmentListItem {
  assessment_id: number
  student_id: number
  learner_name: string
  grade: number
  term: number
  subject: string
  strand: string
  status: string
  submitted_at: string | null
  marking_completed_at: string | null
  released_at: string | null
}

export interface ParentAssessmentPage {
  items: ParentAssessmentListItem[]
  next_cursor: string | null
}

export interface AssessmentAuditEvent {
  event_type: string
  actor_user_id: number
  actor_role: string
  previous_status: string | null
  new_status: string
  version: number | null
  created_at: string
}

export interface ParentAssessmentDetail extends ParentAssessmentListItem {
  difficulty: string
  questions: RevisionQuestion[]
  answers: RevisionAnswer[]
  result: RevisionResult | null
  reviewed_at: string | null
  audit_events: AssessmentAuditEvent[]
}

export type AssignmentStatus = 'draft' | 'assigned' | 'started' | 'submitted' | 'completed' | 'cancelled'
export type AssignmentDifficulty = 'Easy' | 'Medium' | 'Hard'
export type AssignmentAction = 'edit' | 'publish' | 'cancel' | 'review_assessment' | 'view_assessment'

export type AssignmentSubjectOption = CurriculumSubjectOption

export interface AssignmentOptions {
  learner_id: number
  learner_name: string
  grade: 5 | 6 | 7
  terms: Array<1 | 2 | 3>
  subjects: AssignmentSubjectOption[]
  difficulties: AssignmentDifficulty[]
  question_counts: number[]
  display_timezone: string
}

export interface AssignmentSummary {
  id: number
  student_id: number
  learner_name: string
  title: string
  grade: 5 | 6 | 7
  term: 1 | 2 | 3
  subject: string
  strand: string
  difficulty: AssignmentDifficulty
  question_count: number
  status: AssignmentStatus
  due_at: string | null
  is_overdue: boolean
  is_late_submission: boolean
  assessment_id: number | null
  assessment_status: string | null
  version: number
  published_at: string | null
  started_at: string | null
  submitted_at: string | null
  completed_at: string | null
  cancelled_at: string | null
  created_at: string
  updated_at: string
}

export interface AssignmentDetail extends AssignmentSummary {
  instructions: string | null
  allowed_actions: AssignmentAction[]
  linked_assessment: {
    assessment_id: number
    status: string
    review_path: string | null
  } | null
}

export interface AssignmentPage {
  items: AssignmentSummary[]
  next_cursor: string | null
}

export type LearnerAssignmentStatus = 'assigned' | 'started' | 'submitted' | 'completed' | 'cancelled'
export type LearnerAssignmentAction = 'start' | 'continue' | 'view_submission' | 'view_feedback'

export interface LearnerAssignmentSummary {
  id: number
  title: string
  grade: 5 | 6 | 7
  term: 1 | 2 | 3
  subject: string
  strand: string
  difficulty: AssignmentDifficulty
  question_count: number
  status: LearnerAssignmentStatus
  due_at: string | null
  is_overdue: boolean
  is_late_submission: boolean
  has_started: boolean
  has_submitted: boolean
  feedback_available: boolean
  assessment_id: number | null
  assessment_status: string
  next_action: LearnerAssignmentAction | null
  published_at: string
  started_at: string | null
  submitted_at: string | null
  completed_at: string | null
  updated_at: string
}

export interface LearnerAssignmentDetail extends LearnerAssignmentSummary {
  instructions: string | null
  allowed_actions: LearnerAssignmentAction[]
}

export interface LearnerAssignmentPage {
  items: LearnerAssignmentSummary[]
  next_cursor: string | null
}

export interface LearnerAssignmentFilters {
  status?: LearnerAssignmentStatus
  subject?: string
  due?: 'overdue' | 'upcoming' | 'none'
  cursor?: string
  limit?: number
}

export interface LearnerAssignmentStartResponse {
  assignment: LearnerAssignmentDetail
  assessment_id: number
  practice_path: string
}

export interface AssignmentCreateRequest {
  request_id: string
  student_id: number
  term: 1 | 2 | 3
  subject: string
  strand: string
  difficulty: AssignmentDifficulty
  question_count: number
  title?: string
  instructions?: string | null
  due_local?: string
  due_timezone?: string
}

export interface AssignmentUpdateRequest {
  expected_version: number
  student_id?: number
  term?: 1 | 2 | 3
  subject?: string
  strand?: string
  difficulty?: AssignmentDifficulty
  question_count?: number
  title?: string
  instructions?: string | null
  due_local?: string
  due_timezone?: string
  clear_due_date?: boolean
}

export interface AssignmentListFilters {
  studentId?: number
  status?: AssignmentStatus
  subject?: string
  due?: 'overdue' | 'upcoming' | 'none'
  cursor?: string
  limit?: number
}

export interface ParentDashboardIdentity {
  id: number
  full_name: string
  email: string | null
}

export interface ParentDashboardLearner {
  id: number
  name: string
  grade: 5 | 6 | 7
  age_group: string | null
  created_at: string
}

export interface ParentDashboardReviewCounts {
  submitted: number
  marking: number
  marking_failed: number
  needs_review: number
  marked: number
}

export interface ParentDashboardResponse {
  parent: ParentDashboardIdentity
  learners: ParentDashboardLearner[]
  selected_learner: ParentDashboardLearner | null
  progress: ProgressAnalyticsSummary | null
  recent_released: AssessmentHistoryItem[]
  review_counts: ParentDashboardReviewCounts
  review_queue: { items: ParentAssessmentListItem[]; next_cursor: string | null }
}

export interface AssessmentStatusResponse {
  assessment_id: number
  status: string
  message: string
}

export interface LearnerReleasedFeedback {
  assessment_id: number
  subject: string
  strand: string
  released_at: string
  result: RevisionResult
}

export interface CodingLessonRequest {
  grade: 5 | 6 | 7
  topic: string
  lesson_minutes: number
}

export interface CodingLesson {
  title: string
  explanation: string
  real_life_example: string
  activity: string
  quiz: string[]
  parent_notes: string
}

export interface SpiritualLessonRequest {
  grade: 5 | 6 | 7
  theme: string
  lesson_minutes: number
}

export interface SpiritualLesson {
  title: string
  bible_reference: string
  memory_verse_summary: string
  story_lesson: string
  reflection_questions: string[]
  practical_activity: string
  prayer: string
}

export interface ProgressSummary {
  student: Student
  attempts_count: number
  average_percentage: number | null
  recent_attempts: Array<{
    assessment_id: number
    date: string
    grade: number
    term: number
    subject: string
    topic: string
    has_answers: boolean
    is_marked: boolean
    status: string
    score: number | null
    total_marks: number | null
    percentage: number | null
  }>
  learning_interactions: unknown[]
}

export interface ProgressFilters {
  releasedFrom?: string
  releasedTo?: string
  subject?: string
  strand?: string
  grade?: number
  term?: number
}

export interface AnalyticsScope {
  learner_id: number
  released_from: string | null
  released_to: string | null
  subject: string | null
  strand: string | null
  grade: number | null
  term: number | null
}

export interface DataQualitySummary {
  included_released_assessments: number
  excluded_unreleased: number
  excluded_invalid_marks: number
  excluded_legacy_unreconciled: number
}

export interface PracticeArea {
  dimension: 'subject' | 'strand'
  subject: string
  strand: string | null
  average_percentage: number
  assessment_count: number
  latest_percentage: number
  last_released_at: string
  reason: 'average_below_threshold'
}

export interface ProgressAnalyticsSummary {
  scope: AnalyticsScope
  completed_assessments: number
  average_percentage: number | null
  latest_percentage: number | null
  last_released_at: string | null
  practice_areas: PracticeArea[]
  practice_areas_status: 'available' | 'insufficient_data' | 'no_qualifying_areas'
  data_quality: DataQualitySummary
}

export interface AssessmentHistoryItem {
  assessment_id: number
  grade: number
  term: number
  subject: string
  strand: string
  score: number
  total_marks: number
  percentage: number
  submitted_at: string
  marking_completed_at: string
  released_at: string
  marking_version: number
}

export interface AssessmentHistoryPage {
  items: AssessmentHistoryItem[]
  next_cursor: string | null
}

export type PerformanceClassification = 'strong' | 'developing' | 'needs_practice' | 'insufficient_data'

export interface PerformanceGroup {
  subject: string
  strand: string | null
  average_percentage: number
  assessment_count: number
  latest_percentage: number
  last_released_at: string
  classification: PerformanceClassification
}

export interface PerformanceGroupResponse {
  scope: AnalyticsScope
  items: PerformanceGroup[]
  data_quality: DataQualitySummary
}

export interface TrendWindow {
  average_percentage: number
  assessment_count: number
  released_from: string
  released_to: string
}

export interface PerformanceTrendResponse {
  scope: AnalyticsScope
  status: 'available' | 'insufficient_data'
  dimension: 'subject' | 'strand'
  key: string
  earlier: TrendWindow | null
  later: TrendWindow | null
  delta_percentage_points: number | null
  direction: 'improving' | 'stable' | 'declining' | null
  points: AssessmentHistoryItem[]
}

export interface AssessmentActivity {
  kind: 'assessment_released'
  occurred_at: string
  assessment_id: number
  subject: string
  strand: string
  percentage: number
}

export interface ActivityPage {
  items: AssessmentActivity[]
  next_cursor: string | null
}
