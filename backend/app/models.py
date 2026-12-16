from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    grade: Mapped[int] = mapped_column(Integer, nullable=False)
    age_group: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    parent: Mapped["User | None"] = relationship(back_populates="students", foreign_keys=[parent_id])
    learner_account: Mapped["User | None"] = relationship(
        back_populates="student",
        foreign_keys="User.student_id",
        uselist=False,
    )
    attempts: Mapped[list["AssessmentAttempt"]] = relationship(back_populates="student")
    learning_interactions: Mapped[list["LearningInteraction"]] = relationship(back_populates="student")
    assignments: Mapped[list["Assignment"]] = relationship(back_populates="student")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True, index=True)
    username: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"), unique=True, nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    learner_pin_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    learner_access_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    learner_login_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    independent_login_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    learner_session_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    credential_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    suspension_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    suspension_source: Mapped[str | None] = mapped_column(String(40), nullable=True)
    suspended_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    status_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    pin_failed_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pin_locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    parent: Mapped["User | None"] = relationship(remote_side=[id], foreign_keys=[parent_id])
    students: Mapped[list[Student]] = relationship(back_populates="parent", foreign_keys=[Student.parent_id])
    student: Mapped[Student | None] = relationship(back_populates="learner_account", foreign_keys=[student_id])
    learning_interactions: Mapped[list["LearningInteraction"]] = relationship(back_populates="user", foreign_keys="LearningInteraction.user_id")
    learner_sessions: Mapped[list["LearnerSession"]] = relationship(back_populates="user")
    owned_assignments: Mapped[list["Assignment"]] = relationship(
        back_populates="parent", foreign_keys="Assignment.parent_id"
    )


class ParentSession(Base):
    __tablename__ = "parent_sessions"
    __table_args__ = (
        Index("ix_parent_sessions_parent_active", "parent_id", "revoked_at", "expires_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    credential_version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(String(80), nullable=True)
    device_label: Mapped[str | None] = mapped_column(String(120), nullable=True)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GuardianVerification(Base):
    __tablename__ = "guardian_verifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    method: Mapped[str] = mapped_column(String(60), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    assurance_level: Mapped[str] = mapped_column(String(40), nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class GuardianConsent(Base):
    __tablename__ = "guardian_consents"
    __table_args__ = (
        Index("ix_guardian_consents_student_purpose_created", "student_id", "purpose", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False, index=True)
    verification_id: Mapped[int] = mapped_column(ForeignKey("guardian_verifications.id"), nullable=False)
    purpose: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    privacy_notice_version: Mapped[str] = mapped_column(String(40), nullable=False)
    consent_statement_version: Mapped[str] = mapped_column(String(40), nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PrivacyRequest(Base):
    __tablename__ = "privacy_requests"
    __table_args__ = (Index("ix_privacy_requests_parent_status", "parent_id", "status", "requested_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"), nullable=True, index=True)
    request_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending", index=True)
    restriction_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SecurityAuditEvent(Base):
    __tablename__ = "security_audit_events"
    __table_args__ = (Index("ix_security_audit_parent_created", "parent_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"), nullable=True, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    target_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    target_type: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AuthenticationRateLimit(Base):
    __tablename__ = "authentication_rate_limits"
    __table_args__ = (
        Index("ix_auth_rate_limit_scope_window", "scope", "identity_hash", "window_started_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scope: Mapped[str] = mapped_column(String(60), nullable=False)
    identity_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    blocked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    runtime_live_ai_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allowed_openai_models: Mapped[str] = mapped_column(String(500), nullable=False)
    max_ai_requests_per_learner_per_day: Mapped[int] = mapped_column(Integer, nullable=False)
    max_ai_requests_per_household_per_day: Mapped[int] = mapped_column(Integer, nullable=False)
    max_questions_per_request: Mapped[int] = mapped_column(Integer, nullable=False)
    max_marking_requests_per_hour: Mapped[int] = mapped_column(Integer, nullable=False)
    max_daily_provider_spend_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    academic_ai_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    bible_ai_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    learner_practice_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    parent_assignment_generation_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    ai_marking_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    pricing_version: Mapped[str] = mapped_column(String(40), nullable=False, default="unconfigured")
    pricing_currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    input_cost_per_million: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    cached_input_cost_per_million: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    output_cost_per_million: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    change_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)


class AIUsageEvent(Base):
    __tablename__ = "ai_usage_events"
    __table_args__ = (
        Index("ix_ai_usage_created_operation", "created_at", "operation_type"),
        Index("ix_ai_usage_parent_created", "parent_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    operation_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    request_reference: Mapped[str] = mapped_column(String(100), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"), nullable=True, index=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    provider_status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cached_input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estimated_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    pricing_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class HouseholdAISetting(Base):
    __tablename__ = "household_ai_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False, index=True)
    daily_generation_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    daily_cost_ceiling_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class LearnerAISetting(Base):
    __tablename__ = "learner_ai_settings"
    __table_args__ = (
        Index("ix_learner_ai_settings_parent_student", "parent_id", "student_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), unique=True, nullable=False, index=True)
    daily_academic_lesson_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    daily_practice_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    max_practice_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    allow_self_directed_generation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    allow_bible_generation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AIUsageReservation(Base):
    __tablename__ = "ai_usage_reservations"
    __table_args__ = (
        Index("ix_ai_reservation_parent_created", "parent_id", "created_at"),
        Index("ix_ai_reservation_student_created", "student_id", "created_at"),
        Index("ix_ai_reservation_state_expiry", "state", "expires_at"),
        Index(
            "uq_ai_reservation_logical_operation",
            "operation_type",
            "request_reference",
            "parent_id",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    operation_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    request_reference: Mapped[str] = mapped_column(String(100), nullable=False)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"), nullable=True, index=True)
    state: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    request_units: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    reserved_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    actual_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    denial_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class AIProviderAttempt(Base):
    __tablename__ = "ai_provider_attempts"
    __table_args__ = (
        Index("ix_ai_provider_attempt_reservation_number", "reservation_id", "attempt_number", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reservation_id: Mapped[int] = mapped_column(ForeignKey("ai_usage_reservations.id"), nullable=False, index=True)
    usage_event_id: Mapped[int | None] = mapped_column(ForeignKey("ai_usage_events.id"), nullable=True, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    provider_request_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cached_input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    pricing_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class LearnerHandoff(Base):
    __tablename__ = "learner_handoffs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    challenge_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False, index=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class LearnerSession(Base):
    __tablename__ = "learner_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False, index=True)
    credential_version: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    user: Mapped[User] = relationship(back_populates="learner_sessions")


class AssessmentAttempt(Base):
    __tablename__ = "assessment_attempts"
    __table_args__ = (
        Index("ix_assessment_attempts_student_status_release_id", "student_id", "status", "released_at", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False)
    grade: Mapped[int] = mapped_column(Integer, nullable=False)
    term: Mapped[int] = mapped_column(Integer, nullable=False)
    subject: Mapped[str] = mapped_column(String(120), nullable=False)
    topic: Mapped[str] = mapped_column(String(200), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(50), nullable=False)
    question_count: Mapped[int] = mapped_column(Integer, nullable=False)
    questions_json: Mapped[str] = mapped_column(Text, nullable=False)
    question_schema_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    curriculum_catalog_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    curriculum_objective_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    generation_metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    quality_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    student_answers_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_marks: Mapped[float | None] = mapped_column(Float, nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ready", index=True)
    submission_request_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    submission_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    marking_request_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    marking_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    marking_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    marking_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    marking_error: Mapped[str | None] = mapped_column(String(240), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    released_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    student: Mapped[Student] = relationship(back_populates="attempts")
    audit_events: Mapped[list["AssessmentAuditEvent"]] = relationship(back_populates="assessment")
    assignment: Mapped["Assignment | None"] = relationship(back_populates="assessment", uselist=False)


class AssessmentAuditEvent(Base):
    __tablename__ = "assessment_audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessment_attempts.id"), nullable=False, index=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    actor_role: Mapped[str] = mapped_column(String(20), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    previous_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    assessment: Mapped[AssessmentAttempt] = relationship(back_populates="audit_events")


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        CheckConstraint("grade BETWEEN 5 AND 7", name="ck_assignments_grade"),
        CheckConstraint("term BETWEEN 1 AND 3", name="ck_assignments_term"),
        CheckConstraint("question_count BETWEEN 1 AND 10", name="ck_assignments_question_count"),
        CheckConstraint("version >= 1", name="ck_assignments_version"),
        CheckConstraint("difficulty IN ('Easy','Medium','Hard')", name="ck_assignments_difficulty"),
        CheckConstraint(
            "status IN ('draft','assigned','started','submitted','completed','cancelled')",
            name="ck_assignments_status",
        ),
        Index("ix_assignments_parent_status_updated_id", "parent_id", "status", "updated_at", "id"),
        Index("ix_assignments_parent_student_status_updated_id", "parent_id", "student_id", "status", "updated_at", "id"),
        Index("ix_assignments_student_status_due_id", "student_id", "status", "due_at", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False)
    assessment_id: Mapped[int | None] = mapped_column(ForeignKey("assessment_attempts.id"), unique=True, nullable=True)
    request_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    grade: Mapped[int] = mapped_column(Integer, nullable=False)
    term: Mapped[int] = mapped_column(Integer, nullable=False)
    subject: Mapped[str] = mapped_column(String(120), nullable=False)
    strand: Mapped[str] = mapped_column(String(200), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    question_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    publish_request_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    start_request_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    cancel_request_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    parent: Mapped[User] = relationship(back_populates="owned_assignments", foreign_keys=[parent_id])
    student: Mapped[Student] = relationship(back_populates="assignments")
    assessment: Mapped[AssessmentAttempt | None] = relationship(back_populates="assignment")
    audit_events: Mapped[list["AssignmentAuditEvent"]] = relationship(back_populates="assignment")


class AssignmentAuditEvent(Base):
    __tablename__ = "assignment_audit_events"
    __table_args__ = (Index("ix_assignment_audit_assignment_id_id", "assignment_id", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"), nullable=False)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(20), nullable=False)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    previous_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    assignment: Mapped[Assignment] = relationship(back_populates="audit_events")


class LearningInteraction(Base):
    __tablename__ = "learning_interactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    module_name: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    topic: Mapped[str | None] = mapped_column(String(200), nullable=True)
    title: Mapped[str | None] = mapped_column(String(240), nullable=True)
    content_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    assignment_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    learner_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="generated", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    student: Mapped[Student] = relationship(back_populates="learning_interactions")
    user: Mapped[User] = relationship(back_populates="learning_interactions", foreign_keys=[user_id])
