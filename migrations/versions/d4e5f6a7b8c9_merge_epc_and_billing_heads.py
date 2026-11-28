"""Merge billing and EPC progress migration heads.

Revision ID: d4e5f6a7b8c9
Revises: f6a8c2d4e901, 20260927_progress_traceability
"""
revision = "d4e5f6a7b8c9"
down_revision = ("f6a8c2d4e901", "20260927_progress_traceability")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    # A merge revision has no schema operations to reverse.
    pass
