"""Add immutable audit history for action items.

Revision ID: a7b8c9d0e1f2
Revises: f6a1b2c3d4e5
"""
from alembic import op
import sqlalchemy as sa

revision = "a7b8c9d0e1f2"
down_revision = "f6a1b2c3d4e5"
branch_labels = None
depends_on = None

TABLE = "action_item_history"
INDEXES = {
    "ix_action_item_history_action_item_id": ["action_item_id"],
    "ix_action_item_history_user_id": ["user_id"],
    "ix_action_item_history_created_at": ["created_at"],
    "ix_action_item_history_action_created": ["action", "created_at"],
    "ix_action_item_history_item_created": ["action_item_id", "created_at"],
}


def upgrade() -> None:
    bind = op.get_bind()
    if TABLE not in set(sa.inspect(bind).get_table_names()):
        op.create_table(
            TABLE,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("action_item_id", sa.Integer(), sa.ForeignKey("action_items.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("action", sa.String(length=50), nullable=False),
            sa.Column("from_status", sa.String(length=30), nullable=True),
            sa.Column("to_status", sa.String(length=30), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
    existing_indexes = {idx["name"] for idx in sa.inspect(bind).get_indexes(TABLE)}
    for name, columns in INDEXES.items():
        if name not in existing_indexes:
            op.create_index(name, TABLE, columns)


def downgrade() -> None:
    # Action history is immutable audit data; do not erase it on downgrade.
    pass
