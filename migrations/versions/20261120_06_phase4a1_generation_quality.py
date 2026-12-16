"""Add Phase 4A-1 generation provenance and quality metadata."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261120_06"
down_revision = "20261113_05"
branch_labels = None
depends_on = None


COLUMNS = {
    "question_schema_version": sa.String(32),
    "curriculum_catalog_version": sa.String(32),
    "curriculum_objective_id": sa.String(120),
    "generation_metadata_json": sa.Text(),
    "quality_status": sa.String(20),
    "generated_at": sa.DateTime(timezone=True),
}


def upgrade() -> None:
    existing = {column["name"] for column in inspect(op.get_bind()).get_columns("assessment_attempts")}
    with op.batch_alter_table("assessment_attempts") as batch:
        for name, column_type in COLUMNS.items():
            if name not in existing:
                batch.add_column(sa.Column(name, column_type, nullable=True))


def downgrade() -> None:
    existing = {column["name"] for column in inspect(op.get_bind()).get_columns("assessment_attempts")}
    with op.batch_alter_table("assessment_attempts") as batch:
        for name in reversed(COLUMNS):
            if name in existing:
                batch.drop_column(name)
