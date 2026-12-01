#!/usr/bin/env python3
"""Read-only comparison of a live database schema with the application's ORM metadata.

This command never creates, alters, stamps, or drops database objects. It does
not inspect business rows or print connection strings/secrets. A matching
column report is necessary but not sufficient authorization to stamp Alembic:
indexes, constraints, triggers, extensions, and data integrity still require
independent review and a verified restorable backup.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _type_signature(column_type: Any) -> dict[str, Any]:
    affinity = getattr(column_type, "_type_affinity", type(column_type))
    return {
        "affinity": getattr(affinity, "__name__", str(affinity)),
        "length": getattr(column_type, "length", None),
        "precision": getattr(column_type, "precision", None),
        "scale": getattr(column_type, "scale", None),
    }


def build_schema_report(engine: Any, metadata: Any) -> dict[str, Any]:
    """Compare tables, columns, type affinity/size, and nullability (read-only)."""
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    expected_tables = set(metadata.tables.keys())
    missing_tables = sorted(expected_tables - existing_tables)
    unexpected_tables = sorted(existing_tables - expected_tables - {"alembic_version"})

    column_differences: dict[str, dict[str, Any]] = {}
    for table_name in sorted(expected_tables & existing_tables):
        expected = {column.name: column for column in metadata.tables[table_name].columns}
        actual = {column["name"]: column for column in inspector.get_columns(table_name)}
        missing = sorted(set(expected) - set(actual))
        unexpected = sorted(set(actual) - set(expected))
        type_mismatches = []
        nullability_mismatches = []

        for name in sorted(set(expected) & set(actual)):
            expected_type = _type_signature(expected[name].type)
            actual_type = _type_signature(actual[name]["type"])
            if expected_type != actual_type:
                type_mismatches.append({
                    "column": name,
                    "expected": expected_type,
                    "actual": actual_type,
                })
            expected_nullable = bool(expected[name].nullable)
            actual_nullable = bool(actual[name]["nullable"])
            if expected_nullable != actual_nullable:
                nullability_mismatches.append({
                    "column": name,
                    "expected_nullable": expected_nullable,
                    "actual_nullable": actual_nullable,
                })

        if missing or unexpected or type_mismatches or nullability_mismatches:
            column_differences[table_name] = {
                "missing_columns": missing,
                "unexpected_columns": unexpected,
                "type_mismatches": type_mismatches,
                "nullability_mismatches": nullability_mismatches,
            }

    alembic_revisions: list[str] = []
    if "alembic_version" in existing_tables:
        with engine.connect() as connection:
            alembic_revisions = [
                str(row[0])
                for row in connection.execute(
                    text("SELECT version_num FROM alembic_version ORDER BY version_num")
                ).all()
            ]

    columns_match = not missing_tables and not column_differences
    return {
        "database_dialect": engine.dialect.name,
        "alembic_revisions": alembic_revisions,
        "migration_state": (
            "unversioned" if "alembic_version" not in existing_tables or not alembic_revisions
            else "versioned" if len(alembic_revisions) == 1
            else "multiple_heads"
        ),
        "expected_table_count": len(expected_tables),
        "existing_application_table_count": len(existing_tables - {"alembic_version"}),
        "missing_tables": missing_tables,
        "unexpected_tables": unexpected_tables,
        "column_differences": column_differences,
        "table_and_column_schema_matches_metadata": columns_match,
        "stamp_authorized": False,
        "limitations": [
            "Does not compare indexes, unique/check constraints, foreign keys, triggers, extensions, defaults, or business data.",
            "A matching report is not permission to run alembic stamp.",
            "Verify an off-host backup and restore before any schema change.",
        ],
    }


def main() -> int:
    # Force production-safe settings even if an inherited shell environment
    # accidentally enables development schema bootstrap or auto-upgrades.
    os.environ["PMS_ENV"] = "production"
    os.environ["PMS_AUTO_CREATE_DB"] = "0"
    os.environ["AUTO_DB_UPGRADE"] = "0"

    try:
        from pms_app import create_app
        from pms_app.extensions import db

        app = create_app(config_name="production")
        with app.app_context():
            if db.engine.dialect.name != "postgresql":
                raise RuntimeError("Production schema audit requires PostgreSQL.")
            report = build_schema_report(db.engine, db.metadata)
    except Exception as exc:
        # Do not print exception strings that may contain connection details.
        print(json.dumps({
            "status": "error",
            "error_type": type(exc).__name__,
            "message": "Schema audit could not connect or inspect the configured database. Credentials were not printed.",
        }, indent=2))
        return 1

    print(json.dumps(report, indent=2, sort_keys=True, default=str))
    return 0 if report["table_and_column_schema_matches_metadata"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
