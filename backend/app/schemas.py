from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class ParentRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Full name must contain at least 2 characters")
        return normalized

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class LoginRequest(BaseModel):
    email: str | None = Field(default=None, max_length=255)
    username: str | None = Field(default=None, max_length=80)
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=32, max_length=256)
    new_password: str = Field(..., min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not any(character.isalpha() for character in value) or not any(character.isdigit() for character in value):
            raise ValueError("Password must contain a letter and a number")
        return value


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        if not any(character.isalpha() for character in value) or not any(character.isdigit() for character in value):
            raise ValueError("Password must contain a letter and a number")
        return value


class ParentSessionOut(BaseModel):
    session_id: str
    created_at: datetime
    expires_at: datetime
    last_used_at: datetime
    device_label: str | None = None
    current: bool = False


class SessionRevokeRequest(BaseModel):
    parent_password: str = Field(..., min_length=1, max_length=128)


class GenericMessage(BaseModel):
    message: str


class GuardianConsentRequest(BaseModel):
    student_id: int
    parent_password: str = Field(..., min_length=1, max_length=128)
    guardian_declaration: bool
    privacy_notice_version: str = Field(..., min_length=1, max_length=40)
    consent_statement_version: str = Field(..., min_length=1, max_length=40)
    purposes: list[Literal["learner_profile", "academic_learning", "learning_history", "external_ai", "bible_learning"]]

    @model_validator(mode="after")
    def require_affirmative_consent(self):
        if not self.guardian_declaration:
            raise ValueError("Guardian authority must be affirmed")
        if not self.purposes:
            raise ValueError("At least one consent purpose is required")
        return self


class GuardianConsentWithdrawalRequest(BaseModel):
    student_id: int
    parent_password: str = Field(..., min_length=1, max_length=128)
    purposes: list[Literal["learner_profile", "academic_learning", "learning_history", "external_ai", "bible_learning"]]


class PrivacyRequestCreate(BaseModel):
    student_id: int
    request_type: Literal["learner_export", "learner_deletion"]
    parent_password: str = Field(..., min_length=1, max_length=128)


class PrivacyRequestOut(BaseModel):
    id: int
    student_id: int | None
    request_type: str
    status: str
    restriction_reason: str | None
    requested_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str | None = None
    username: str | None = None
    role: str
    parent_id: int | None = None
    student_id: int | None = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class LearnerPinConfigureRequest(BaseModel):
    parent_password: str = Field(..., min_length=1, max_length=128)
    pin: str = Field(..., pattern=r"^\d{6}$")


class ParentPasswordRequest(BaseModel):
    parent_password: str = Field(..., min_length=1, max_length=128)


class LearnerAccessStatus(BaseModel):
    student_id: int
    pin_configured: bool
    access_enabled: bool
    login_id: str | None = None
    independent_login_enabled: bool = False


class LearnerDirectLoginRequest(BaseModel):
    login_id: str = Field(..., min_length=20, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    pin: str = Field(..., pattern=r"^\d{6}$")

    @field_validator("login_id")
    @classmethod
    def normalize_login_id(cls, value: str) -> str:
        return value.strip().lower()


class LearnerIndependentAccessRequest(BaseModel):
    parent_password: str = Field(..., min_length=1, max_length=128)
    enabled: bool


class LearnerHandoffOut(BaseModel):
    challenge: str
    expires_in_seconds: int
    learner: "StudentOut"


class LearnerRedeemRequest(BaseModel):
    challenge: str = Field(..., min_length=32, max_length=256)
    pin: str = Field(..., pattern=r"^\d{6}$")


class StudentCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    grade: int = Field(..., ge=5, le=7)
    age_group: str | None = Field(default=None, max_length=50)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Learner name must contain at least 2 characters")
        return normalized

    @field_validator("age_group")
    @classmethod
    def normalize_age_group(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class StudentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    grade: int | None = Field(default=None, ge=5, le=7)
    age_group: str | None = Field(default=None, max_length=50)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Learner name must contain at least 2 characters")
        return normalized

    @field_validator("age_group")
    @classmethod
    def normalize_age_group(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def require_update_field(self):
        if not self.model_fields_set:
            raise ValueError("At least one learner profile field is required")
        return self


class StudentOut(BaseModel):
    id: int
    parent_id: int | None = None
    name: str
    grade: int
    age_group: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class LearnerIdentityOut(BaseModel):
    user: UserOut
    learner: StudentOut


class LearnerAccountCreate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    username: str = Field(..., min_length=3, max_length=80, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(..., min_length=8, max_length=128)


class RevisionGenerateRequest(BaseModel):
    student_id: int
    term: int = Field(..., ge=1, le=3)
    subject: str = Field(..., min_length=2, max_length=120)
    topic: str = Field(default="General Revision", min_length=2, max_length=200)
    difficulty: str = Field(default="Medium", pattern="^(Easy|Medium|Hard)$")
    question_count: int = Field(default=5, ge=1, le=10)


class RevisionQuestion(BaseModel):
    id: int
    question: str
    expected_answer: str
    marking_guide: str
    marks: int
    skill_tested: str


class RevisionGenerateResponse(BaseModel):
    assessment_id: int
    student_id: int
    grade: int
    term: int
    subject: str
    topic: str
    difficulty: str
    questions: list[RevisionQuestion]


class CurriculumSourceReference(BaseModel):
    title: str
    url: str
    version: str
    verification_date: str


class CurriculumObjectiveOption(BaseModel):
    id: str
    learning_outcome: str
    source_page: str
    question_formats: list[str]
    verification_status: str
    generation_enabled: bool


class CurriculumSubStrandOption(BaseModel):
    id: str
    name: str
    verification_status: str
    objectives: list[CurriculumObjectiveOption]


class CurriculumStrandOption(BaseModel):
    id: str
    name: str
    verification_status: str
    source: CurriculumSourceReference | None = None
    sub_strands: list[CurriculumSubStrandOption]


class LearnerPracticeSubject(BaseModel):
    id: str
    name: str
    official_name: str
    verification_status: str
    generation_mode: str
    source: CurriculumSourceReference
    strands: list[str]
    strand_options: list[CurriculumStrandOption]


class LearnerPracticeOptions(BaseModel):
    learner_name: str
    grade: int
    terms: list[int]
    subjects: list[LearnerPracticeSubject]
    difficulty: list[str]
    question_counts: list[int]


class AssignmentSubjectOption(BaseModel):
    id: str
    name: str
    official_name: str
    verification_status: str
    generation_mode: str
    source: CurriculumSourceReference
    strands: list[str]
    strand_options: list[CurriculumStrandOption]


class AssignmentOptions(BaseModel):
    learner_id: int
    learner_name: str
    grade: int
    terms: list[int]
    subjects: list[AssignmentSubjectOption]
    difficulties: list[str]
    question_counts: list[int]
    display_timezone: str


class _AssignmentTextMixin(BaseModel):
    @field_validator("title", "instructions", check_fields=False)
    @classmethod
    def normalize_plain_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if "<" in normalized or ">" in normalized:
            raise ValueError("HTML markup is not allowed")
        return normalized or None


class AssignmentCreateRequest(_AssignmentTextMixin):
    request_id: str = Field(..., min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    student_id: int
    term: int = Field(..., ge=1, le=3)
    subject: str = Field(..., min_length=2, max_length=120)
    strand: str = Field(..., min_length=2, max_length=200)
    difficulty: str = Field(..., pattern="^(Easy|Medium|Hard)$")
    question_count: int = Field(..., ge=1, le=10)
    title: str | None = Field(default=None, max_length=160)
    instructions: str | None = Field(default=None, max_length=2000)
    due_local: str | None = Field(default=None, max_length=40)
    due_timezone: str | None = Field(default=None, max_length=64)

    model_config = {"extra": "forbid"}

    @model_validator(mode="after")
    def validate_due_pair(self):
        if bool(self.due_local) != bool(self.due_timezone):
            raise ValueError("due_local and due_timezone must be supplied together")
        return self


class AssignmentUpdateRequest(_AssignmentTextMixin):
    expected_version: int = Field(..., ge=1)
    student_id: int | None = None
    term: int | None = Field(default=None, ge=1, le=3)
    subject: str | None = Field(default=None, min_length=2, max_length=120)
    strand: str | None = Field(default=None, min_length=2, max_length=200)
    difficulty: str | None = Field(default=None, pattern="^(Easy|Medium|Hard)$")
    question_count: int | None = Field(default=None, ge=1, le=10)
    title: str | None = Field(default=None, max_length=160)
    instructions: str | None = Field(default=None, max_length=2000)
    due_local: str | None = Field(default=None, max_length=40)
    due_timezone: str | None = Field(default=None, max_length=64)
    clear_due_date: bool = False

    model_config = {"extra": "forbid"}

    @model_validator(mode="after")
    def validate_patch(self):
        changes = self.model_fields_set - {"expected_version"}
        if not changes or changes == {"clear_due_date"} and not self.clear_due_date:
            raise ValueError("At least one assignment field is required")
        if bool(self.due_local) != bool(self.due_timezone):
            raise ValueError("due_local and due_timezone must be supplied together")
        if self.clear_due_date and self.due_local:
            raise ValueError("clear_due_date cannot be combined with a new due date")
        return self


class AssignmentActionRequest(BaseModel):
    request_id: str = Field(..., min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    expected_version: int = Field(..., ge=1)

    model_config = {"extra": "forbid"}


class AssignmentCancelRequest(AssignmentActionRequest):
    reason: str | None = Field(default=None, max_length=240)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if "<" in normalized or ">" in normalized:
            raise ValueError("HTML markup is not allowed")
        return normalized or None


AssignmentStatus = Literal["draft", "assigned", "started", "submitted", "completed", "cancelled"]


class AssignmentSummary(BaseModel):
    id: int
    student_id: int
    learner_name: str
    title: str
    grade: int
    term: int
    subject: str
    strand: str
    difficulty: str
    question_count: int
    status: AssignmentStatus
    due_at: datetime | None = None
    is_overdue: bool
    is_late_submission: bool
    assessment_id: int | None = None
    assessment_status: str | None = None
    version: int
    published_at: datetime | None = None
    started_at: datetime | None = None
    submitted_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class LinkedAssessmentSummary(BaseModel):
    assessment_id: int
    status: str
    review_path: str | None = None


class AssignmentDetail(AssignmentSummary):
    instructions: str | None = None
    allowed_actions: list[str]
    linked_assessment: LinkedAssessmentSummary | None = None


class AssignmentPage(BaseModel):
    items: list[AssignmentSummary]
    next_cursor: str | None = None


LearnerAssignmentStatus = Literal["assigned", "started", "submitted", "completed", "cancelled"]
LearnerAssignmentAction = Literal["start", "continue", "view_submission", "view_feedback"]


class LearnerAssignmentSummary(BaseModel):
    id: int
    title: str
    grade: int
    term: int
    subject: str
    strand: str
    difficulty: str
    question_count: int
    status: LearnerAssignmentStatus
    due_at: datetime | None = None
    is_overdue: bool
    is_late_submission: bool
    has_started: bool
    has_submitted: bool
    feedback_available: bool
    assessment_id: int | None = None
    assessment_status: str
    next_action: LearnerAssignmentAction | None = None
    published_at: datetime
    started_at: datetime | None = None
    submitted_at: datetime | None = None
    completed_at: datetime | None = None
    updated_at: datetime


class LearnerAssignmentDetail(LearnerAssignmentSummary):
    instructions: str | None = None
    allowed_actions: list[LearnerAssignmentAction]


class LearnerAssignmentPage(BaseModel):
    items: list[LearnerAssignmentSummary]
    next_cursor: str | None = None


class LearnerAssignmentStartRequest(BaseModel):
    request_id: str = Field(..., min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")

    model_config = {"extra": "forbid"}


class LearnerAssignmentStartResponse(BaseModel):
    assignment: LearnerAssignmentDetail
    assessment_id: int
    practice_path: str


class LearnerPracticeGenerateRequest(BaseModel):
    request_id: str = Field(..., min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    term: int = Field(..., ge=1, le=3)
    subject: str = Field(..., min_length=2, max_length=120)
    strand: str = Field(..., min_length=2, max_length=200)
    difficulty: str = Field(default="Medium", pattern="^(Easy|Medium|Hard)$")
    question_count: int = Field(default=5, ge=1, le=10)

    model_config = {"extra": "forbid"}


class LearningPackageGenerateRequest(BaseModel):
    request_id: str = Field(..., min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    generation_mode: Literal["general", "cbc_aligned"]
    term: int = Field(default=1, ge=1, le=3)
    subject_id: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    topic: str = Field(..., min_length=2, max_length=120)
    difficulty: Literal["Easy", "Medium", "Hard"] = "Medium"
    question_count: int = Field(default=5)
    learning_objective: str | None = Field(default=None, max_length=240)
    strand_id: str | None = Field(default=None, max_length=120)
    sub_strand_id: str | None = Field(default=None, max_length=160)
    objective_id: str | None = Field(default=None, max_length=200)
    language: Literal["English", "Kiswahili"] = "English"

    model_config = {"extra": "forbid"}


class LearningWorkedExample(BaseModel):
    title: str
    problem: str
    steps: list[str]
    solution: str


class LearningLessonResponse(BaseModel):
    assessment_id: int
    generation_mode: Literal["general", "cbc_aligned"]
    grade: int
    term: int
    subject_id: str
    subject: str
    topic: str
    difficulty: str
    lesson_title: str
    objectives: list[str]
    explanation: str
    key_concepts: list[str]
    worked_examples: list[LearningWorkedExample]
    curriculum_provenance: dict[str, Any] | None = None
    questions: list["LearnerPracticeQuestion"]
    practice_path: str


LearningLibraryAction = Literal["open_lesson", "resume_practice", "view_submission", "view_feedback"]


class LearningLibraryItem(BaseModel):
    assessment_id: int
    lesson_title: str
    subject_id: str
    subject: str
    topic: str
    grade: int
    difficulty: str
    generation_mode: Literal["general", "cbc_aligned"]
    created_at: datetime
    assessment_status: str
    practice_status: str
    feedback_available: bool
    allowed_actions: list[LearningLibraryAction]
    lesson_path: str
    practice_path: str


class LearningLibraryPage(BaseModel):
    items: list[LearningLibraryItem]
    next_cursor: str | None = None


class BibleLearningGenerateRequest(BaseModel):
    request_id: str = Field(..., min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    category_id: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    topic_id: str = Field(..., min_length=2, max_length=100, pattern=r"^[a-z0-9-]+$")
    difficulty: Literal["Easy", "Medium", "Hard"] = "Medium"
    question_count: Literal[5] = 5

    model_config = {"extra": "forbid"}


class BibleLearningLessonResponse(BaseModel):
    assessment_id: int
    catalog_version: str
    category_id: str
    category: str
    topic_id: str
    topic: str
    grade: int
    difficulty: str
    lesson_title: str
    objectives: list[str]
    scripture_references: list[str]
    scripture_summary: str
    scripture_text_policy: Literal["references_and_paraphrases_only"]
    story_or_explanation: str
    spiritual_lessons: list[str]
    practical_examples: list[str]
    reflection_questions: list[str]
    questions: list["LearnerPracticeQuestion"]
    quiz_path: str


class BibleLearningLibraryItem(BaseModel):
    assessment_id: int
    category_id: str
    category: str
    topic_id: str
    topic: str
    lesson_title: str
    scripture_references: list[str]
    created_at: datetime
    assessment_status: str
    allowed_actions: list[LearningLibraryAction]
    lesson_path: str
    quiz_path: str


class BibleLearningLibraryPage(BaseModel):
    items: list[BibleLearningLibraryItem]
    next_cursor: str | None = None


class LearnerPracticeQuestion(BaseModel):
    id: int
    question: str
    marks: int
    skill_tested: str
    question_type: str = "text"


class LearnerPracticeAssessment(BaseModel):
    assessment_id: int
    grade: int
    term: int
    subject: str
    strand: str
    difficulty: str
    status: str
    questions: list[LearnerPracticeQuestion]
    answers: list["AnswerItem"] | None = None
    submitted_at: datetime | None = None


class LearnerAssessmentSubmissionRequest(BaseModel):
    request_id: str = Field(..., min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    answers: list["AnswerItem"] = Field(default_factory=list, max_length=10)

    model_config = {"extra": "forbid"}


class LearnerAssessmentSubmissionReceipt(BaseModel):
    assessment_id: int
    status: str
    submission_version: int
    submitted_at: datetime
    answered_count: int
    unanswered_count: int
    message: str


class ParentAssessmentListItem(BaseModel):
    assessment_id: int
    student_id: int
    learner_name: str
    grade: int
    term: int
    subject: str
    strand: str
    status: str
    submitted_at: datetime | None
    marking_completed_at: datetime | None
    released_at: datetime | None


class ParentAssessmentPage(BaseModel):
    items: list[ParentAssessmentListItem]
    next_cursor: str | None = None


class LearnerAssessmentListItem(BaseModel):
    assessment_id: int
    subject: str
    strand: str
    status: str
    submitted_at: datetime | None
    released_at: datetime | None


class AssessmentAuditEventOut(BaseModel):
    event_type: str
    actor_user_id: int
    actor_role: str
    previous_status: str | None
    new_status: str
    version: int | None
    created_at: datetime


class ParentAssessmentDetail(BaseModel):
    assessment_id: int
    student_id: int
    learner_name: str
    grade: int
    term: int
    subject: str
    strand: str
    difficulty: str
    status: str
    questions: list[RevisionQuestion]
    answers: list["AnswerItem"]
    result: "RevisionSubmitResponse | None"
    submitted_at: datetime | None
    marking_completed_at: datetime | None
    reviewed_at: datetime | None
    released_at: datetime | None
    audit_events: list[AssessmentAuditEventOut]


class AssessmentActionRequest(BaseModel):
    request_id: str = Field(..., min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")

    model_config = {"extra": "forbid"}


class AssessmentStatusResponse(BaseModel):
    assessment_id: int
    status: str
    message: str


class LearnerReleasedFeedback(BaseModel):
    assessment_id: int
    subject: str
    strand: str
    released_at: datetime
    result: "RevisionSubmitResponse"


class AnswerItem(BaseModel):
    question_id: int
    answer: str = Field(..., max_length=2000)


class RevisionSubmitRequest(BaseModel):
    assessment_id: int
    answers: list[AnswerItem]


class RevisionAnswersResponse(BaseModel):
    assessment_id: int
    answers_count: int
    message: str


class MarkedQuestion(BaseModel):
    question_id: int
    question: str
    student_answer: str
    expected_answer: str
    marks_awarded: float
    total_marks: float
    feedback: str


class RevisionSubmitResponse(BaseModel):
    assessment_id: int
    score: float
    total_marks: float
    percentage: float
    overall_feedback: str
    weak_areas: list[str]
    strengths: list[str]
    recommendations: list[str]
    marked_questions: list[MarkedQuestion]


class CodingLessonRequest(BaseModel):
    grade: int = Field(..., ge=5, le=7)
    topic: str = Field(default="What is a computer?", min_length=2, max_length=200)
    lesson_minutes: int = Field(default=20, ge=5, le=45)


class CodingLessonResponse(BaseModel):
    title: str
    explanation: str
    real_life_example: str
    activity: str
    quiz: list[str]
    parent_notes: str


class SpiritualLessonRequest(BaseModel):
    grade: int = Field(..., ge=5, le=7)
    theme: str = Field(default="Peace and courage", min_length=2, max_length=200)
    lesson_minutes: int = Field(default=15, ge=5, le=45)


class SpiritualLessonResponse(BaseModel):
    title: str
    bible_reference: str
    memory_verse_summary: str
    story_lesson: str
    reflection_questions: list[str]
    practical_activity: str
    prayer: str


class HobbyActivityRequest(BaseModel):
    student_id: int
    category: str = Field(..., pattern="^(Music|Drawing|Creativity)$")
    difficulty: str = Field(default="Beginner", pattern="^(Beginner|Intermediate|Challenge)$")
    available_time_minutes: int = Field(default=30, ge=10, le=120)
    available_materials: str = Field(default="Paper, pencil, and household items", max_length=300)
    activity_type: str = Field(default="Hands-on project", max_length=120)


class HobbyActivityResponse(BaseModel):
    title: str
    objective: str
    materials: list[str]
    steps: list[str]
    estimated_time: str
    reflection_questions: list[str]
    parent_involvement: str
    follow_up_activity: str


class LearningInteractionCreate(BaseModel):
    student_id: int
    module_name: str = Field(..., pattern="^(coding_ai|spiritual_guide|hobbies_creativity)$")
    category: str | None = Field(default=None, max_length=120)
    topic: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=240)
    content_json: dict | list | None = None
    assignment_json: dict | list | None = None
    learner_response: str | None = None
    status: str = Field(default="generated", pattern="^(generated|assigned|completed|reviewed)$")


class LearningInteractionUpdate(BaseModel):
    learner_response: str | None = None
    status: str | None = Field(default=None, pattern="^(generated|assigned|completed|reviewed)$")
    assignment_json: dict | list | None = None


class LearningInteractionOut(BaseModel):
    id: int
    student_id: int
    user_id: int
    module_name: str
    category: str | None = None
    topic: str | None = None
    title: str | None = None
    content_json: dict | list | None = None
    assignment_json: dict | list | None = None
    learner_response: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime


class ProgressItem(BaseModel):
    assessment_id: int
    date: datetime
    grade: int
    term: int
    subject: str
    topic: str
    has_answers: bool = False
    is_marked: bool = False
    status: str
    score: float | None
    total_marks: float | None
    percentage: float | None


class ProgressSummary(BaseModel):
    student: StudentOut
    attempts_count: int
    average_percentage: float | None
    recent_attempts: list[ProgressItem]
    learning_interactions: list[LearningInteractionOut] = Field(default_factory=list)


class AnalyticsScope(BaseModel):
    learner_id: int
    released_from: datetime | None = None
    released_to: datetime | None = None
    subject: str | None = None
    strand: str | None = None
    grade: int | None = None
    term: int | None = None


class DataQualitySummary(BaseModel):
    included_released_assessments: int = 0
    excluded_unreleased: int = 0
    excluded_invalid_marks: int = 0
    excluded_legacy_unreconciled: int = 0


class PracticeArea(BaseModel):
    dimension: str
    subject: str
    strand: str | None = None
    average_percentage: float
    assessment_count: int
    latest_percentage: float
    last_released_at: datetime
    reason: str = "average_below_threshold"


class ProgressAnalyticsSummary(BaseModel):
    scope: AnalyticsScope
    completed_assessments: int
    average_percentage: float | None
    latest_percentage: float | None
    last_released_at: datetime | None
    practice_areas: list[PracticeArea] = Field(default_factory=list)
    practice_areas_status: str
    data_quality: DataQualitySummary


class AssessmentHistoryItem(BaseModel):
    assessment_id: int
    grade: int
    term: int
    subject: str
    strand: str
    score: float
    total_marks: float
    percentage: float
    submitted_at: datetime
    marking_completed_at: datetime
    released_at: datetime
    marking_version: int


class AssessmentHistoryPage(BaseModel):
    items: list[AssessmentHistoryItem]
    next_cursor: str | None = None


class PerformanceGroup(BaseModel):
    subject: str
    strand: str | None = None
    average_percentage: float
    assessment_count: int
    latest_percentage: float
    last_released_at: datetime
    classification: str


class PerformanceGroupResponse(BaseModel):
    scope: AnalyticsScope
    items: list[PerformanceGroup]
    data_quality: DataQualitySummary


class TrendWindow(BaseModel):
    average_percentage: float
    assessment_count: int
    released_from: datetime
    released_to: datetime


class PerformanceTrendResponse(BaseModel):
    scope: AnalyticsScope
    status: str
    dimension: str
    key: str
    earlier: TrendWindow | None = None
    later: TrendWindow | None = None
    delta_percentage_points: float | None = None
    direction: str | None = None
    points: list[AssessmentHistoryItem] = Field(default_factory=list)


class AssessmentActivity(BaseModel):
    kind: str = "assessment_released"
    occurred_at: datetime
    assessment_id: int
    subject: str
    strand: str
    percentage: float


class ActivityPage(BaseModel):
    items: list[AssessmentActivity]
    next_cursor: str | None = None


class ParentDashboardIdentity(BaseModel):
    id: int
    full_name: str
    email: str | None = None


class ParentDashboardLearner(BaseModel):
    id: int
    name: str
    grade: int
    age_group: str | None = None
    created_at: datetime


class ParentDashboardReviewCounts(BaseModel):
    submitted: int = 0
    marking: int = 0
    marking_failed: int = 0
    needs_review: int = 0
    marked: int = 0


class ParentDashboardReviewPage(BaseModel):
    items: list[ParentAssessmentListItem] = Field(default_factory=list)
    next_cursor: str | None = None


class ParentDashboardResponse(BaseModel):
    parent: ParentDashboardIdentity
    learners: list[ParentDashboardLearner] = Field(default_factory=list)
    selected_learner: ParentDashboardLearner | None = None
    progress: ProgressAnalyticsSummary | None = None
    recent_released: list[AssessmentHistoryItem] = Field(default_factory=list)
    review_counts: ParentDashboardReviewCounts
    review_queue: ParentDashboardReviewPage
