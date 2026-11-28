"""Ensure EPC fields and their index exist on daily reports.

Revision ID: e4c9d7a2b1f0
Revises: c7e4a19b2d80
Create Date: 2026-09-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e4c9d7a2b1f0"
down_revision: Union[str, Sequence[str], None] = "c7e4a19b2d80"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "daily_reports" not in set(inspector.get_table_names()):
        return

    columns = {col["name"] for col in inspector.get_columns("daily_reports")}
    if "epc_phase" not in columns:
        op.add_column("daily_reports", sa.Column("epc_phase", sa.String(length=40), nullable=True))

    # Check the index independently: a prior partial migration may have added
    # the column but failed before creating its index.
    indexes = {idx["name"] for idx in sa.inspect(bind).get_indexes("daily_reports")}
    if "ix_daily_reports_epc_phase" not in indexes:
        op.create_index("ix_daily_reports_epc_phase", "daily_reports", ["epc_phase"])

    for name, column in (
        ("work_area", sa.Column("work_area", sa.String(length=120), nullable=True)),
        ("shift", sa.Column("shift", sa.String(length=30), nullable=True)),
        ("lost_time_hours", sa.Column("lost_time_hours", sa.Numeric(8, 2), nullable=True)),
        ("materials_received", sa.Column("materials_received", sa.JSON(), nullable=True)),
        ("engineering_outputs", sa.Column("engineering_outputs", sa.JSON(), nullable=True)),
    ):
        if name not in columns:
            op.add_column("daily_reports", column)


def downgrade() -> None:
    # EPC reporting fields may contain live operational data; preserve them.
    pass
