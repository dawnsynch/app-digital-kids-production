from datetime import datetime, timezone
from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text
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
    learner_session_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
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
