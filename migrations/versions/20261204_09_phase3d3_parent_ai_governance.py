"""Add Phase 3D-3 parent AI controls and atomic usage reservations."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision = "20261204_09"
down_revision = "20261203_08"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing = set(inspector.get_table_names())
    system_columns = {column["name"] for column in inspector.get_columns("system_settings")}
    if "cached_input_cost_per_million" not in system_columns:
        with op.batch_alter_table("system_settings") as batch:
            batch.add_column(sa.Column("cached_input_cost_per_million", sa.Numeric(12, 6), nullable=True))

    if "household_ai_settings" not in existing:
        op.create_table(
            "household_ai_settings",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("daily_generation_limit", sa.Integer(), nullable=False),
            sa.Column("daily_cost_ceiling_usd", sa.Numeric(12, 4), nullable=True),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_household_ai_settings_parent_id", "household_ai_settings", ["parent_id"], unique=True)

    if "learner_ai_settings" not in existing:
        op.create_table(
            "learner_ai_settings",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id"), nullable=False),
            sa.Column("daily_academic_lesson_limit", sa.Integer(), nullable=False),
            sa.Column("daily_practice_limit", sa.Integer(), nullable=False),
            sa.Column("max_practice_questions", sa.Integer(), nullable=False),
            sa.Column("allow_self_directed_generation", sa.Boolean(), nullable=False),
            sa.Column("allow_bible_generation", sa.Boolean(), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_learner_ai_settings_parent_id", "learner_ai_settings", ["parent_id"])
        op.create_index("ix_learner_ai_settings_student_id", "learner_ai_settings", ["student_id"], unique=True)
        op.create_index("ix_learner_ai_settings_parent_student", "learner_ai_settings", ["parent_id", "student_id"], unique=True)

    if "ai_usage_reservations" not in existing:
        op.create_table(
            "ai_usage_reservations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("operation_type", sa.String(60), nullable=False),
            sa.Column("request_reference", sa.String(100), nullable=False),
            sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id"), nullable=True),
            sa.Column("state", sa.String(24), nullable=False),
            sa.Column("request_units", sa.Integer(), nullable=False),
            sa.Column("reserved_cost_usd", sa.Numeric(12, 6), nullable=True),
            sa.Column("actual_cost_usd", sa.Numeric(12, 6), nullable=True),
            sa.Column("denial_code", sa.String(60), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_ai_usage_reservations_operation_type", "ai_usage_reservations", ["operation_type"])
        op.create_index("ix_ai_usage_reservations_parent_id", "ai_usage_reservations", ["parent_id"])
        op.create_index("ix_ai_usage_reservations_student_id", "ai_usage_reservations", ["student_id"])
        op.create_index("ix_ai_usage_reservations_state", "ai_usage_reservations", ["state"])
        op.create_index("ix_ai_usage_reservations_expires_at", "ai_usage_reservations", ["expires_at"])
        op.create_index("ix_ai_reservation_parent_created", "ai_usage_reservations", ["parent_id", "created_at"])
        op.create_index("ix_ai_reservation_student_created", "ai_usage_reservations", ["student_id", "created_at"])
        op.create_index("ix_ai_reservation_state_expiry", "ai_usage_reservations", ["state", "expires_at"])
        op.create_index("uq_ai_reservation_logical_operation", "ai_usage_reservations", ["operation_type", "request_reference", "parent_id"], unique=True)

    if "ai_provider_attempts" not in existing:
        op.create_table(
            "ai_provider_attempts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("reservation_id", sa.Integer(), sa.ForeignKey("ai_usage_reservations.id"), nullable=False),
            sa.Column("usage_event_id", sa.Integer(), sa.ForeignKey("ai_usage_events.id"), nullable=True),
            sa.Column("attempt_number", sa.Integer(), nullable=False),
            sa.Column("model", sa.String(100), nullable=True),
            sa.Column("provider_request_id", sa.String(120), nullable=True),
            sa.Column("status", sa.String(30), nullable=False),
            sa.Column("input_tokens", sa.Integer(), nullable=True),
            sa.Column("output_tokens", sa.Integer(), nullable=True),
            sa.Column("cached_input_tokens", sa.Integer(), nullable=True),
            sa.Column("duration_ms", sa.Integer(), nullable=True),
            sa.Column("provider_retries", sa.Integer(), nullable=False),
            sa.Column("estimated_cost_usd", sa.Numeric(12, 6), nullable=True),
            sa.Column("pricing_version", sa.String(40), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_ai_provider_attempts_reservation_id", "ai_provider_attempts", ["reservation_id"])
        op.create_index("ix_ai_provider_attempts_usage_event_id", "ai_provider_attempts", ["usage_event_id"])
        op.create_index("ix_ai_provider_attempts_status", "ai_provider_attempts", ["status"])
        op.create_index("ix_ai_provider_attempt_reservation_number", "ai_provider_attempts", ["reservation_id", "attempt_number"], unique=True)


def downgrade() -> None:
    op.drop_table("ai_provider_attempts")
    op.drop_table("ai_usage_reservations")
    op.drop_table("learner_ai_settings")
    op.drop_table("household_ai_settings")
    with op.batch_alter_table("system_settings") as batch:
        batch.drop_column("cached_input_cost_per_million")
