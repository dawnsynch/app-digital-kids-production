"""Add Phase 3B parent-managed CBC assignments and append-only audit."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261113_05"
down_revision = "20261110_04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "assignments" not in tables:
        op.create_table(
        "assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id"), nullable=False),
        sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("assessment_attempts.id"), nullable=True),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("grade", sa.Integer(), nullable=False),
        sa.Column("term", sa.Integer(), nullable=False),
        sa.Column("subject", sa.String(120), nullable=False),
        sa.Column("strand", sa.String(200), nullable=False),
        sa.Column("difficulty", sa.String(20), nullable=False),
        sa.Column("question_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("publish_request_id", sa.String(64), nullable=True),
        sa.Column("start_request_id", sa.String(64), nullable=True),
        sa.Column("cancel_request_id", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.CheckConstraint("grade BETWEEN 5 AND 7", name="ck_assignments_grade"),
        sa.CheckConstraint("term BETWEEN 1 AND 3", name="ck_assignments_term"),
        sa.CheckConstraint("question_count BETWEEN 1 AND 10", name="ck_assignments_question_count"),
        sa.CheckConstraint("version >= 1", name="ck_assignments_version"),
        sa.CheckConstraint("difficulty IN ('Easy','Medium','Hard')", name="ck_assignments_difficulty"),
        sa.CheckConstraint("status IN ('draft','assigned','started','submitted','completed','cancelled')", name="ck_assignments_status"),
        sa.UniqueConstraint("assessment_id", name="uq_assignments_assessment_id"),
        sa.UniqueConstraint("request_id", name="uq_assignments_request_id"),
        sa.UniqueConstraint("publish_request_id", name="uq_assignments_publish_request_id"),
        sa.UniqueConstraint("start_request_id", name="uq_assignments_start_request_id"),
        sa.UniqueConstraint("cancel_request_id", name="uq_assignments_cancel_request_id"),
        )
        op.create_index("ix_assignments_parent_status_updated_id", "assignments", ["parent_id", "status", "updated_at", "id"])
        op.create_index("ix_assignments_parent_student_status_updated_id", "assignments", ["parent_id", "student_id", "status", "updated_at", "id"])
        op.create_index("ix_assignments_student_status_due_id", "assignments", ["student_id", "status", "due_at", "id"])

    if "assignment_audit_events" not in tables:
        op.create_table(
        "assignment_audit_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("assignment_id", sa.Integer(), sa.ForeignKey("assignments.id"), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("actor_role", sa.String(20), nullable=False),
        sa.Column("event_type", sa.String(48), nullable=False),
        sa.Column("previous_status", sa.String(20), nullable=True),
        sa.Column("new_status", sa.String(20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.String(64), nullable=True),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_assignment_audit_assignment_id_id", "assignment_audit_events", ["assignment_id", "id"])
        op.create_index("ix_assignment_audit_events_event_type", "assignment_audit_events", ["event_type"])


def downgrade() -> None:
    tables = set(inspect(op.get_bind()).get_table_names())
    if "assignment_audit_events" in tables:
        op.drop_table("assignment_audit_events")
    if "assignments" in tables:
        op.drop_table("assignments")
