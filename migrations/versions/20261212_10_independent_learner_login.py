"""Add opaque identifiers for independent learner login."""

import secrets

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision = "20261212_10"
down_revision = "20261204_09"
branch_labels = None
depends_on = None


def _new_login_id(existing: set[str]) -> str:
    while True:
        candidate = f"lk_{secrets.token_urlsafe(18).lower()}"
        if candidate not in existing:
            existing.add(candidate)
            return candidate


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("users")}

    with op.batch_alter_table("users") as batch:
        if "learner_login_id" not in columns:
            batch.add_column(sa.Column("learner_login_id", sa.String(64), nullable=True))
        if "independent_login_enabled" not in columns:
            batch.add_column(
                sa.Column(
                    "independent_login_enabled",
                    sa.Boolean(),
                    nullable=False,
                    server_default=sa.false(),
                )
            )

    users = sa.table(
        "users",
        sa.column("id", sa.Integer()),
        sa.column("role", sa.String()),
        sa.column("learner_login_id", sa.String()),
        sa.column("learner_pin_hash", sa.String()),
        sa.column("learner_access_enabled", sa.Boolean()),
        sa.column("independent_login_enabled", sa.Boolean()),
    )
    existing = set(bind.execute(sa.select(users.c.learner_login_id).where(users.c.learner_login_id.is_not(None))).scalars())
    learners = bind.execute(
        sa.select(users.c.id, users.c.learner_pin_hash, users.c.learner_access_enabled).where(users.c.role == "learner")
    ).all()
    for user_id, pin_hash, access_enabled in learners:
        bind.execute(
            users.update().where(users.c.id == user_id).values(
                learner_login_id=_new_login_id(existing),
                independent_login_enabled=bool(pin_hash and access_enabled),
            )
        )

    indexes = {index["name"] for index in inspect(bind).get_indexes("users")}
    if "ix_users_learner_login_id" not in indexes:
        op.create_index("ix_users_learner_login_id", "users", ["learner_login_id"], unique=True)


def downgrade() -> None:
    indexes = {index["name"] for index in inspect(op.get_bind()).get_indexes("users")}
    if "ix_users_learner_login_id" in indexes:
        op.drop_index("ix_users_learner_login_id", table_name="users")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("independent_login_enabled")
        batch.drop_column("learner_login_id")
