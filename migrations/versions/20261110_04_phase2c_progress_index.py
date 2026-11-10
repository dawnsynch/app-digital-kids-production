"""Add the measured Phase 2C released-assessment lookup index."""

from alembic import op
from sqlalchemy import inspect

revision = "20261110_04"
down_revision = "20261110_03"
branch_labels = None
depends_on = None

INDEX_NAME = "ix_assessment_attempts_student_status_release_id"


def upgrade() -> None:
    bind = op.get_bind()
    indexes = {index["name"] for index in inspect(bind).get_indexes("assessment_attempts")}
    if INDEX_NAME not in indexes:
        op.create_index(
            INDEX_NAME,
            "assessment_attempts",
            ["student_id", "status", "released_at", "id"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    indexes = {index["name"] for index in inspect(bind).get_indexes("assessment_attempts")}
    if INDEX_NAME in indexes:
        op.drop_index(INDEX_NAME, table_name="assessment_attempts")
