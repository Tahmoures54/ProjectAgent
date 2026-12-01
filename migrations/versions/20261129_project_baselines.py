"""Add versioned, immutable project baseline snapshots.

Revision ID: 20261129_project_baselines
Revises: d4e5f6a7b8c9
"""
from alembic import op
import sqlalchemy as sa

revision = "20261129_project_baselines"
down_revision = "d4e5f6a7b8c9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # The initial schema revision creates tables from current ORM metadata.
    # On a fresh install that metadata already includes these new tables.
    # Existing installations at the previous Alembic head do not, so create
    # them here only when absent.
    if not inspector.has_table("project_baselines"):
        op.create_table(
            "project_baselines",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
            sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
            sa.Column("effective_from", sa.Date(), nullable=True),
            sa.Column("baseline_start_date", sa.Date(), nullable=True),
            sa.Column("baseline_finish_date", sa.Date(), nullable=True),
            sa.Column("budget_at_completion", sa.Numeric(18, 2), nullable=True),
            sa.Column("currency", sa.String(length=10), nullable=True),
            sa.Column("source", sa.String(length=80), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("approved_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("approved_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.CheckConstraint("version > 0", name="ck_project_baselines_positive_version"),
            sa.CheckConstraint("status IN ('draft', 'approved', 'superseded')", name="ck_project_baselines_status"),
            sa.UniqueConstraint("project_id", "version", name="uq_project_baselines_project_version"),
        )
        op.create_index("ix_project_baselines_company_id", "project_baselines", ["company_id"])
        op.create_index("ix_project_baselines_project_id", "project_baselines", ["project_id"])
        op.create_index("ix_project_baselines_status", "project_baselines", ["status"])
        op.create_index("ix_project_baselines_project_status", "project_baselines", ["project_id", "status"])
        op.create_index(
            "uq_project_baselines_one_approved",
            "project_baselines",
            ["project_id"],
            unique=True,
            sqlite_where=sa.text("status = 'approved'"),
            postgresql_where=sa.text("status = 'approved'"),
        )

    inspector = sa.inspect(bind)
    if not inspector.has_table("project_baseline_items"):
        op.create_table(
            "project_baseline_items",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("baseline_id", sa.Integer(), sa.ForeignKey("project_baselines.id", ondelete="CASCADE"), nullable=False),
            sa.Column("contract_item_id", sa.Integer(), sa.ForeignKey("contract_items.id", ondelete="SET NULL"), nullable=True),
            sa.Column("contract_id", sa.Integer(), sa.ForeignKey("contracts.id", ondelete="SET NULL"), nullable=True),
            sa.Column("wbs_code", sa.String(length=80), nullable=True),
            sa.Column("cbs_code", sa.String(length=80), nullable=True),
            sa.Column("item_title", sa.String(length=200), nullable=False),
            sa.Column("currency", sa.String(length=10), nullable=True),
            sa.Column("bac", sa.Numeric(18, 2), nullable=True),
            sa.Column("baseline_start_date", sa.Date(), nullable=True),
            sa.Column("baseline_end_date", sa.Date(), nullable=True),
            sa.Column("estimated_duration", sa.Numeric(18, 4), nullable=True),
            sa.Column("is_milestone", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("planned_progress_curve", sa.JSON(), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.CheckConstraint("bac IS NULL OR bac >= 0", name="ck_project_baseline_items_nonnegative_bac"),
            sa.CheckConstraint(
                "baseline_start_date IS NULL OR baseline_end_date IS NULL OR baseline_end_date >= baseline_start_date",
                name="ck_project_baseline_items_date_order",
            ),
            sa.UniqueConstraint("baseline_id", "contract_item_id", name="uq_project_baseline_items_item"),
        )
        op.create_index("ix_project_baseline_items_baseline_id", "project_baseline_items", ["baseline_id"])
        op.create_index("ix_project_baseline_items_contract_item_id", "project_baseline_items", ["contract_item_id"])
        op.create_index("ix_project_baseline_items_contract_id", "project_baseline_items", ["contract_id"])
        op.create_index(
            "ix_project_baseline_items_baseline_sort",
            "project_baseline_items",
            ["baseline_id", "sort_order"],
        )


    # Keep the migration safe for databases where the baseline tables were
    # created by an earlier partial rollout before schedule metadata existed.
    inspector = sa.inspect(bind)
    if inspector.has_table("project_baseline_items"):
        existing_columns = {column["name"] for column in inspector.get_columns("project_baseline_items")}
        if "estimated_duration" not in existing_columns:
            op.add_column(
                "project_baseline_items",
                sa.Column("estimated_duration", sa.Numeric(18, 4), nullable=True),
            )
        if "is_milestone" not in existing_columns:
            op.add_column(
                "project_baseline_items",
                sa.Column("is_milestone", sa.Boolean(), nullable=False, server_default=sa.false()),
            )


def downgrade() -> None:
    op.drop_table("project_baseline_items")
    op.drop_table("project_baselines")
