"""Initial schema baseline for a genuinely empty database.

The baseline creates the complete schema from the current SQLAlchemy metadata.
It deliberately refuses to run against an unversioned, non-empty database:
create_all(checkfirst=True) cannot reconcile missing columns in existing tables,
and silently continuing could leave a partially upgraded production schema.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "eb596cd712d0"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    existing_tables = set(sa.inspect(bind).get_table_names())
    application_tables = existing_tables - {"alembic_version"}

    if application_tables:
        sample = ", ".join(sorted(application_tables)[:8])
        raise RuntimeError(
            "Refusing to apply the initial baseline to a non-empty, "
            "unversioned database. Existing application tables were found "
            f"({sample}). Back up the database, verify its schema against "
            "this release, then follow the legacy-database adoption procedure "
            "in docs/PRODUCTION_MIGRATIONS.md. Do not stamp an unverified schema."
        )

    # Import all model modules before using metadata.
    import pms_app.models  # noqa: F401
    from pms_app.extensions import db

    db.metadata.create_all(bind=bind, checkfirst=True)


def downgrade() -> None:
    # Never drop the application schema automatically.
    pass
