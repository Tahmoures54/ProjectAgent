"""Allow all four standard CPM relationship types in working and baseline graphs.

Revision ID: 20261204_cpm_relationships
Revises: 20261201_baseline_sched_meta
"""
from alembic import op
import sqlalchemy as sa

revision = "20261204_cpm_relationships"
down_revision = "20261201_baseline_sched_meta"
branch_labels = None
depends_on = None


def _expand_relationship_check(table_name: str, old_name: str, new_name: str) -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table(table_name):
        return

    existing = {
        constraint.get("name")
        for constraint in inspector.get_check_constraints(table_name)
    }
    recreate = "always" if bind.dialect.name == "sqlite" else "auto"
    with op.batch_alter_table(table_name, recreate=recreate) as batch:
        if old_name in existing:
            batch.drop_constraint(old_name, type_="check")
        if new_name in existing:
            batch.drop_constraint(new_name, type_="check")
        batch.create_check_constraint(
            new_name,
            "relationship_type IN ('FS', 'SS', 'FF', 'SF')",
        )


def upgrade() -> None:
    _expand_relationship_check(
        "schedule_dependencies",
        "ck_schedule_dependencies_fs_only",
        "ck_schedule_dependencies_relationship_type",
    )
    _expand_relationship_check(
        "project_baseline_dependencies",
        "ck_project_baseline_dependencies_fs_only",
        "ck_project_baseline_dependencies_relationship_type",
    )


def downgrade() -> None:
    # Do not silently invalidate SS/FF/SF data or rewrite approved snapshots.
    # This schema change is intentionally forward-only.
    pass
