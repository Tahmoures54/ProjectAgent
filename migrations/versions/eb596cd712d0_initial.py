"""Initial schema baseline.

This is the schema baseline for fresh installations. The metadata is imported
from the application models so the baseline stays aligned with the schema that
ships with this release. Follow-up migrations are defensive/idempotent.
Existing installations already stamped at this revision are not recreated.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "eb596cd712d0"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Import all model modules before using metadata.
    import pms_app.models  # noqa: F401
    from pms_app.extensions import db

    db.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    # Baseline downgrade is intentionally non-destructive. Dropping every
    # application table here could destroy production data unexpectedly.
    pass
