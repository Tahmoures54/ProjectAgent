"""Create append-only actual cost ledger.

Revision ID: 20261129_actual_cost_ledger
Revises: 20261129_project_baselines
"""
from alembic import op
import sqlalchemy as sa

revision = "20261129_actual_cost_ledger"
down_revision = "20261129_project_baselines"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("actual_cost_entries"):
        op.create_table(
            "actual_cost_entries",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
            sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("contract_item_id", sa.Integer(), sa.ForeignKey("contract_items.id", ondelete="CASCADE"), nullable=False),
            sa.Column("cost_date", sa.Date(), nullable=False),
            sa.Column("amount", sa.Numeric(18, 2), nullable=False),
            sa.Column("currency", sa.String(10), nullable=False),
            sa.Column("source_reference", sa.String(120), nullable=True),
            sa.Column("description", sa.String(500), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
            sa.Column("reversal_of_id", sa.Integer(), sa.ForeignKey("actual_cost_entries.id", ondelete="RESTRICT"), nullable=True),
            sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("posted_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("posted_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.CheckConstraint("amount <> 0", name="ck_actual_cost_entries_nonzero_amount"),
            sa.CheckConstraint("status IN ('draft', 'posted')", name="ck_actual_cost_entries_status"),
            sa.CheckConstraint("length(currency) BETWEEN 3 AND 10", name="ck_actual_cost_entries_currency_length"),
            sa.UniqueConstraint("reversal_of_id", name="uq_actual_cost_entries_reversal_of"),
        )
        for col in ("company_id", "project_id", "contract_item_id", "cost_date", "status", "source_reference"):
            op.create_index(f"ix_actual_cost_entries_{col}", "actual_cost_entries", [col])
        op.create_index("ix_actual_cost_entries_item_date_status", "actual_cost_entries", ["contract_item_id", "cost_date", "status"])
        op.create_index("ix_actual_cost_entries_project_date_status", "actual_cost_entries", ["project_id", "cost_date", "status"])


def downgrade() -> None:
    op.drop_table("actual_cost_entries")
