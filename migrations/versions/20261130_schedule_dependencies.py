"""Add project-scoped schedule dependencies for CPM.

Revision ID: 20261130_schedule_dependencies
Revises: 20261129_actual_cost_ledger
"""
from alembic import op
import sqlalchemy as sa

revision = "20261130_schedule_dependencies"
down_revision = "20261129_actual_cost_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if "schedule_dependencies" in set(sa.inspect(bind).get_table_names()):
        return

    op.create_table(
        "schedule_dependencies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("predecessor_item_id", sa.Integer(), sa.ForeignKey("contract_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("successor_item_id", sa.Integer(), sa.ForeignKey("contract_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("relationship_type", sa.String(length=2), nullable=False, server_default="FS"),
        sa.Column("lag_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "predecessor_item_id <> successor_item_id",
            name="ck_schedule_dependencies_not_self",
        ),
        sa.CheckConstraint(
            "relationship_type = 'FS'",
            name="ck_schedule_dependencies_fs_only",
        ),
        sa.CheckConstraint(
            "lag_days BETWEEN -3650 AND 3650",
            name="ck_schedule_dependencies_lag_range",
        ),
        sa.UniqueConstraint(
            "project_id",
            "predecessor_item_id",
            "successor_item_id",
            name="uq_schedule_dependency_project_pair",
        ),
    )
    op.create_index("ix_schedule_dependencies_company_id", "schedule_dependencies", ["company_id"])
    op.create_index("ix_schedule_dependencies_project_id", "schedule_dependencies", ["project_id"])
    op.create_index("ix_schedule_dependencies_predecessor_item_id", "schedule_dependencies", ["predecessor_item_id"])
    op.create_index("ix_schedule_dependencies_successor_item_id", "schedule_dependencies", ["successor_item_id"])
    op.create_index(
        "ix_schedule_dependencies_project_predecessor",
        "schedule_dependencies",
        ["project_id", "predecessor_item_id"],
    )
    op.create_index(
        "ix_schedule_dependencies_project_successor",
        "schedule_dependencies",
        ["project_id", "successor_item_id"],
    )


def downgrade() -> None:
    # Dependencies define schedule logic and may be part of an approved plan.
    # Keep them intact on downgrade; use an explicit forward correction instead.
    pass
