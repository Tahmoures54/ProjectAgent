"""Optimize Progress Traceability history lookups.

Revision ID: 20260927_progress_traceability
Revises: a7b8c9d0e1f2
Create Date: 2026-09-27
"""
from alembic import op
import sqlalchemy as sa

revision = "20260927_progress_traceability"
down_revision = "a7b8c9d0e1f2"
branch_labels = None
depends_on = None

INDEX_NAME = "ix_daily_report_progress_traceability_history"


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "daily_report_progress" not in set(inspector.get_table_names()):
        raise RuntimeError("daily_report_progress table is required before traceability indexes")
    existing = {idx["name"] for idx in inspector.get_indexes("daily_report_progress")}
    if INDEX_NAME not in existing:
        op.create_index(
            INDEX_NAME,
            "daily_report_progress",
            ["project_id", "contract_item_id", "location", "structure_tag", "created_at", "id"],
            unique=False,
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "daily_report_progress" in set(inspector.get_table_names()):
        existing = {idx["name"] for idx in inspector.get_indexes("daily_report_progress")}
        if INDEX_NAME in existing:
            op.drop_index(INDEX_NAME, table_name="daily_report_progress")
