"""Capture schedule dependencies in immutable baseline snapshots.

Revision ID: 20261130_baseline_schedule_deps
Revises: 20261130_schedule_dependencies
"""
from alembic import op
import sqlalchemy as sa

revision = "20261130_baseline_schedule_deps"
down_revision = "20261130_schedule_dependencies"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if "project_baseline_dependencies" in set(sa.inspect(bind).get_table_names()):
        return

    op.create_table(
        "project_baseline_dependencies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("baseline_id", sa.Integer(), sa.ForeignKey("project_baselines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("predecessor_baseline_item_id", sa.Integer(), sa.ForeignKey("project_baseline_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("successor_baseline_item_id", sa.Integer(), sa.ForeignKey("project_baseline_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("relationship_type", sa.String(length=2), nullable=False, server_default="FS"),
        sa.Column("lag_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "predecessor_baseline_item_id <> successor_baseline_item_id",
            name="ck_project_baseline_dependencies_not_self",
        ),
        sa.CheckConstraint(
            "relationship_type = 'FS'",
            name="ck_project_baseline_dependencies_fs_only",
        ),
        sa.CheckConstraint(
            "lag_days BETWEEN -3650 AND 3650",
            name="ck_project_baseline_dependencies_lag_range",
        ),
        sa.UniqueConstraint(
            "baseline_id",
            "predecessor_baseline_item_id",
            "successor_baseline_item_id",
            name="uq_project_baseline_dependency_pair",
        ),
    )
    op.create_index(
        "ix_project_baseline_dependencies_baseline_id",
        "project_baseline_dependencies",
        ["baseline_id"],
    )
    op.create_index(
        "ix_project_baseline_dependencies_predecessor_baseline_item_id",
        "project_baseline_dependencies",
        ["predecessor_baseline_item_id"],
    )
    op.create_index(
        "ix_project_baseline_dependencies_successor_baseline_item_id",
        "project_baseline_dependencies",
        ["successor_baseline_item_id"],
    )
    op.create_index(
        "ix_project_baseline_dependencies_baseline_predecessor",
        "project_baseline_dependencies",
        ["baseline_id", "predecessor_baseline_item_id"],
    )
    op.create_index(
        "ix_project_baseline_dependencies_baseline_successor",
        "project_baseline_dependencies",
        ["baseline_id", "successor_baseline_item_id"],
    )


def downgrade() -> None:
    # Baseline schedule logic is part of the approved audit record.
    # Preserve it; use a forward migration for corrections.
    pass
