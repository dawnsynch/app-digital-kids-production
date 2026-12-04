"""Add Phase 3D-2 System Admin Lite controls."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision = "20261203_08"
down_revision = "20261202_07"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    user_columns = {column["name"] for column in inspector.get_columns("users")}
    audit_columns = {
        column["name"] for column in inspector.get_columns("security_audit_events")
    }
    existing_tables = set(inspector.get_table_names())
    if (
        {
            "suspended_at",
            "suspension_reason",
            "suspension_source",
            "suspended_by_user_id",
            "status_version",
        }.issubset(user_columns)
        and {
            "actor_user_id",
            "target_user_id",
            "target_type",
        }.issubset(audit_columns)
        and {"system_settings", "ai_usage_events"}.issubset(existing_tables)
    ):
        return

    with op.batch_alter_table("users") as batch:
        batch.add_column(
            sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch.add_column(sa.Column("suspension_reason", sa.String(240), nullable=True))
        batch.add_column(sa.Column("suspension_source", sa.String(40), nullable=True))
        batch.add_column(sa.Column("suspended_by_user_id", sa.Integer(), nullable=True))
        batch.add_column(
            sa.Column(
                "status_version", sa.Integer(), nullable=False, server_default="1"
            )
        )
        batch.create_foreign_key(
            "fk_users_suspended_by_user_id", "users", ["suspended_by_user_id"], ["id"]
        )
        batch.create_index("ix_users_suspended_at", ["suspended_at"])

    with op.batch_alter_table("security_audit_events") as batch:
        batch.add_column(sa.Column("actor_user_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("target_user_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("target_type", sa.String(40), nullable=True))
        batch.create_foreign_key(
            "fk_security_audit_actor", "users", ["actor_user_id"], ["id"]
        )
        batch.create_foreign_key(
            "fk_security_audit_target", "users", ["target_user_id"], ["id"]
        )
        batch.create_index("ix_security_audit_events_actor_user_id", ["actor_user_id"])
        batch.create_index(
            "ix_security_audit_events_target_user_id", ["target_user_id"]
        )
        batch.create_index("ix_security_audit_events_target_type", ["target_type"])

    op.create_table(
        "system_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("runtime_live_ai_enabled", sa.Boolean(), nullable=False),
        sa.Column("allowed_openai_models", sa.String(500), nullable=False),
        sa.Column("max_ai_requests_per_learner_per_day", sa.Integer(), nullable=False),
        sa.Column(
            "max_ai_requests_per_household_per_day", sa.Integer(), nullable=False
        ),
        sa.Column("max_questions_per_request", sa.Integer(), nullable=False),
        sa.Column("max_marking_requests_per_hour", sa.Integer(), nullable=False),
        sa.Column("max_daily_provider_spend_usd", sa.Numeric(12, 4), nullable=True),
        sa.Column("academic_ai_enabled", sa.Boolean(), nullable=False),
        sa.Column("bible_ai_enabled", sa.Boolean(), nullable=False),
        sa.Column("learner_practice_enabled", sa.Boolean(), nullable=False),
        sa.Column("parent_assignment_generation_enabled", sa.Boolean(), nullable=False),
        sa.Column("ai_marking_enabled", sa.Boolean(), nullable=False),
        sa.Column("pricing_version", sa.String(40), nullable=False),
        sa.Column("pricing_currency", sa.String(3), nullable=False),
        sa.Column("input_cost_per_million", sa.Numeric(12, 6), nullable=True),
        sa.Column("output_cost_per_million", sa.Numeric(12, 6), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "updated_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True
        ),
        sa.Column("change_reason", sa.String(240), nullable=True),
    )

    op.create_table(
        "ai_usage_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("operation_type", sa.String(60), nullable=False),
        sa.Column("request_reference", sa.String(100), nullable=False),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column(
            "student_id", sa.Integer(), sa.ForeignKey("students.id"), nullable=True
        ),
        sa.Column("model", sa.String(100), nullable=True),
        sa.Column("prompt_version", sa.String(80), nullable=True),
        sa.Column("provider_status", sa.String(30), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("cached_input_tokens", sa.Integer(), nullable=True),
        sa.Column("provider_attempts", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("estimated_cost", sa.Numeric(12, 6), nullable=True),
        sa.Column("pricing_version", sa.String(40), nullable=True),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_ai_usage_events_operation_type", "ai_usage_events", ["operation_type"]
    )
    op.create_index("ix_ai_usage_events_parent_id", "ai_usage_events", ["parent_id"])
    op.create_index("ix_ai_usage_events_student_id", "ai_usage_events", ["student_id"])
    op.create_index(
        "ix_ai_usage_events_provider_status", "ai_usage_events", ["provider_status"]
    )
    op.create_index(
        "ix_ai_usage_created_operation",
        "ai_usage_events",
        ["created_at", "operation_type"],
    )
    op.create_index(
        "ix_ai_usage_parent_created", "ai_usage_events", ["parent_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("ai_usage_events")
    op.drop_table("system_settings")
    with op.batch_alter_table("security_audit_events") as batch:
        batch.drop_index("ix_security_audit_events_target_type")
        batch.drop_index("ix_security_audit_events_target_user_id")
        batch.drop_index("ix_security_audit_events_actor_user_id")
        batch.drop_column("target_type")
        batch.drop_column("target_user_id")
        batch.drop_column("actor_user_id")
    with op.batch_alter_table("users") as batch:
        batch.drop_index("ix_users_suspended_at")
        batch.drop_column("status_version")
        batch.drop_column("suspended_by_user_id")
        batch.drop_column("suspension_source")
        batch.drop_column("suspension_reason")
        batch.drop_column("suspended_at")
