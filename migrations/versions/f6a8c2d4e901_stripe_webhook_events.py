"""Persist Stripe webhook event ids for idempotent processing.

Revision ID: f6a8c2d4e901
Revises: e4c9d7a2b1f0
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f6a8c2d4e901"
down_revision: Union[str, Sequence[str], None] = "e4c9d7a2b1f0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if "stripe_webhook_events" in set(sa.inspect(bind).get_table_names()):
        return

    op.create_table(
        "stripe_webhook_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_id", sa.String(length=255), nullable=False),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="processing"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(), nullable=False),
        sa.Column("processed_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint(
            "status in ('processing', 'processed', 'failed')",
            name="ck_stripe_webhook_events_status",
        ),
    )
    op.create_index("ix_stripe_webhook_events_event_id", "stripe_webhook_events", ["event_id"], unique=True)
    op.create_index("ix_stripe_webhook_events_event_type", "stripe_webhook_events", ["event_type"])
    op.create_index("ix_stripe_webhook_events_status", "stripe_webhook_events", ["status"])


def downgrade() -> None:
    # Event receipts are an audit trail; do not delete them on downgrade.
    pass
