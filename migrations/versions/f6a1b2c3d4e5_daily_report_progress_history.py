"""Create the daily report progress history table and indexes.

Revision ID: f6a1b2c3d4e5
Revises: e4c9d7a2b1f0
Create Date: 2026-09-27
"""
from alembic import op
import sqlalchemy as sa

revision = "f6a1b2c3d4e5"
down_revision = "e4c9d7a2b1f0"
branch_labels = None
depends_on = None

TABLE = "daily_report_progress"
INDEXES = {
    "ix_daily_report_progress_report_id": ["report_id"],
    "ix_daily_report_progress_contract_item_id": ["contract_item_id"],
    "ix_daily_report_progress_company_id": ["company_id"],
    "ix_daily_report_progress_project_id": ["project_id"],
    "ix_daily_report_progress_structure_tag": ["structure_tag"],
    "ix_daily_report_progress_applied_by_id": ["applied_by_id"],
    "ix_daily_report_progress_created_at": ["created_at"],
    "ix_daily_report_progress_project_item": ["project_id", "contract_item_id"],
    "ix_daily_report_progress_project_location": ["project_id", "location"],
    "ix_daily_report_progress_project_tag": ["project_id", "structure_tag"],
}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if TABLE not in set(inspector.get_table_names()):
        op.create_table(
            TABLE,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("report_id", sa.Integer(), sa.ForeignKey("daily_reports.id", ondelete="CASCADE"), nullable=False),
            sa.Column("contract_item_id", sa.Integer(), sa.ForeignKey("contract_items.id", ondelete="CASCADE"), nullable=False),
            sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
            sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("location", sa.String(length=160), nullable=True),
            sa.Column("structure_tag", sa.String(length=120), nullable=True),
            sa.Column("progress_percent", sa.Numeric(5, 2), nullable=True),
            sa.Column("quantity_done", sa.Numeric(18, 4), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("applied_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
    existing_indexes = {idx["name"] for idx in sa.inspect(bind).get_indexes(TABLE)}
    for name, columns in INDEXES.items():
        if name not in existing_indexes:
            op.create_index(name, TABLE, columns)


def downgrade() -> None:
    # Progress history is operational audit data; retain it on downgrade.
    pass
