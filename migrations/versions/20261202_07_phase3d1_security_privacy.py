"""Add Phase 3D-1 security, consent and privacy controls."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261202_07"
down_revision = "20261120_06"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    user_columns = {column["name"] for column in inspector.get_columns("users")}
    if "credential_version" not in user_columns:
        with op.batch_alter_table("users") as batch:
            batch.add_column(sa.Column("credential_version", sa.Integer(), nullable=False, server_default="0"))

    new_tables = {
        "parent_sessions", "password_reset_tokens", "guardian_verifications",
        "guardian_consents", "privacy_requests", "security_audit_events",
        "authentication_rate_limits",
    }
    # The historical base migration creates current metadata on a brand-new
    # database. In that case the Phase 3D tables already exist and this
    # revision only needs to record its version.
    if new_tables.issubset(set(inspect(bind).get_table_names())):
        return

    op.create_table(
        "parent_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.String(64), nullable=False, unique=True),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("credential_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("revocation_reason", sa.String(80)),
        sa.Column("device_label", sa.String(120)),
    )
    op.create_index("ix_parent_sessions_session_id", "parent_sessions", ["session_id"], unique=True)
    op.create_index("ix_parent_sessions_parent_id", "parent_sessions", ["parent_id"])
    op.create_index("ix_parent_sessions_expires_at", "parent_sessions", ["expires_at"])
    op.create_index("ix_parent_sessions_parent_active", "parent_sessions", ["parent_id", "revoked_at", "expires_at"])

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_password_reset_tokens_parent_id", "password_reset_tokens", ["parent_id"])
    op.create_index("ix_password_reset_tokens_token_hash", "password_reset_tokens", ["token_hash"], unique=True)
    op.create_index("ix_password_reset_tokens_expires_at", "password_reset_tokens", ["expires_at"])

    op.create_table(
        "guardian_verifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("method", sa.String(60), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("assurance_level", sa.String(40), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("suspended_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_guardian_verifications_parent_id", "guardian_verifications", ["parent_id"])
    op.create_index("ix_guardian_verifications_status", "guardian_verifications", ["status"])

    op.create_table(
        "guardian_consents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id"), nullable=False),
        sa.Column("verification_id", sa.Integer(), sa.ForeignKey("guardian_verifications.id"), nullable=False),
        sa.Column("purpose", sa.String(60), nullable=False),
        sa.Column("privacy_notice_version", sa.String(40), nullable=False),
        sa.Column("consent_statement_version", sa.String(40), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_guardian_consents_parent_id", "guardian_consents", ["parent_id"])
    op.create_index("ix_guardian_consents_student_id", "guardian_consents", ["student_id"])
    op.create_index("ix_guardian_consents_purpose", "guardian_consents", ["purpose"])
    op.create_index("ix_guardian_consents_student_purpose_created", "guardian_consents", ["student_id", "purpose", "created_at"])

    op.create_table(
        "privacy_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id")),
        sa.Column("request_type", sa.String(40), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("restriction_reason", sa.String(240)),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_privacy_requests_parent_id", "privacy_requests", ["parent_id"])
    op.create_index("ix_privacy_requests_student_id", "privacy_requests", ["student_id"])
    op.create_index("ix_privacy_requests_request_type", "privacy_requests", ["request_type"])
    op.create_index("ix_privacy_requests_status", "privacy_requests", ["status"])
    op.create_index("ix_privacy_requests_parent_status", "privacy_requests", ["parent_id", "status", "requested_at"])

    op.create_table(
        "security_audit_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id")),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("outcome", sa.String(20), nullable=False),
        sa.Column("metadata_json", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_security_audit_events_parent_id", "security_audit_events", ["parent_id"])
    op.create_index("ix_security_audit_events_student_id", "security_audit_events", ["student_id"])
    op.create_index("ix_security_audit_events_event_type", "security_audit_events", ["event_type"])
    op.create_index("ix_security_audit_parent_created", "security_audit_events", ["parent_id", "created_at"])

    op.create_table(
        "authentication_rate_limits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scope", sa.String(60), nullable=False),
        sa.Column("identity_hash", sa.String(64), nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("blocked_until", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_auth_rate_limit_scope_window", "authentication_rate_limits", ["scope", "identity_hash", "window_started_at"])


def downgrade() -> None:
    op.drop_table("authentication_rate_limits")
    op.drop_table("security_audit_events")
    op.drop_table("privacy_requests")
    op.drop_table("guardian_consents")
    op.drop_table("guardian_verifications")
    op.drop_table("password_reset_tokens")
    op.drop_table("parent_sessions")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("credential_version")
