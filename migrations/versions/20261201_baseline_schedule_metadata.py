"""Preserve CPM duration and milestone metadata in baseline snapshots.

Revision ID: 20261201_baseline_schedule_metadata
Revises: 20261130_baseline_schedule_deps
"""
from alembic import op
import sqlalchemy as sa

revision = "20261201_baseline_schedule_metadata"
down_revision = "20261130_baseline_schedule_deps"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("project_baseline_items"):
        # The earlier baseline migration owns table creation. Keep this
        # revision safe when a database has not yet reached that revision.
        return

    columns = {column["name"] for column in inspector.get_columns("project_baseline_items")}
    if "estimated_duration" not in columns:
        op.add_column(
            "project_baseline_items",
            sa.Column("estimated_duration", sa.Numeric(18, 4), nullable=True),
        )
    if "is_milestone" not in columns:
        op.add_column(
            "project_baseline_items",
            sa.Column("is_milestone", sa.Boolean(), nullable=False, server_default=sa.false()),
        )


def downgrade() -> None:
    # Preserve approved baseline semantics and historical schedule metadata.
    # Use an explicit forward correction instead of dropping snapshot data.
    pass
