import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from tests.postgres_helpers import isolated_postgres_schema


ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI = ROOT / "migrations" / "alembic.ini"


def _alembic_config(database_url: str) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


def test_fresh_database_upgrades_to_head(tmp_path):
    database_path = tmp_path / "fresh.sqlite"
    config = _alembic_config(f"sqlite:///{database_path.as_posix()}")

    command.upgrade(config, "head")

    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {
            "users",
            "companies",
            "projects",
            "daily_reports",
            "daily_report_history",
            "daily_report_progress",
            "action_item_history",
            "concerns",
            "concern_comments",
            "concern_history",
            "alembic_version",
            "stripe_webhook_events",
            "project_baselines",
            "project_baseline_items",
            "actual_cost_entries",
            "schedule_dependencies",
            "project_baseline_dependencies",
        }.issubset(tables)

        baseline_item_columns = {column["name"] for column in inspector.get_columns("project_baseline_items")}
        assert {"estimated_duration", "is_milestone"}.issubset(baseline_item_columns)

        user_columns = {column["name"] for column in inspector.get_columns("users")}
        assert {"two_fa_enabled", "two_fa_secret", "two_fa_backup_hashes"}.issubset(user_columns)

        report_columns = {column["name"] for column in inspector.get_columns("daily_reports")}
        assert {
            "epc_phase",
            "work_area",
            "shift",
            "lost_time_hours",
            "materials_received",
            "engineering_outputs",
        }.issubset(report_columns)

        indexes = {index["name"] for index in inspector.get_indexes("daily_reports")}
        assert "ix_daily_reports_epc_phase" in indexes

        schedule_checks = {c["name"]: c["sqltext"] for c in inspector.get_check_constraints("schedule_dependencies")}
        baseline_checks = {c["name"]: c["sqltext"] for c in inspector.get_check_constraints("project_baseline_dependencies")}
        assert "ck_schedule_dependencies_relationship_type" in schedule_checks
        assert "FS" in schedule_checks["ck_schedule_dependencies_relationship_type"]
        assert "SF" in schedule_checks["ck_schedule_dependencies_relationship_type"]
        assert "ck_project_baseline_dependencies_relationship_type" in baseline_checks
        assert "FF" in baseline_checks["ck_project_baseline_dependencies_relationship_type"]

        with engine.connect() as connection:
            revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert revision == "20261204_cpm_relationships"
    finally:
        engine.dispose()


def test_unversioned_legacy_database_fails_closed(tmp_path):
    database_path = tmp_path / "legacy.sqlite"
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE legacy_business_data (id INTEGER PRIMARY KEY)"))
    finally:
        engine.dispose()

    config = _alembic_config(f"sqlite:///{database_path.as_posix()}")
    with pytest.raises(RuntimeError, match="non-empty, unversioned database"):
        command.upgrade(config, "head")

    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        assert "legacy_business_data" in inspect(engine).get_table_names()
    finally:
        engine.dispose()


@pytest.mark.skipif(not os.getenv("POSTGRES_TEST_URL"), reason="PostgreSQL CI service is not configured")
def test_postgresql_fresh_database_upgrades_to_head():
    base_url = os.environ["POSTGRES_TEST_URL"]
    with isolated_postgres_schema(base_url) as database_url:
        config = _alembic_config(database_url)
        command.upgrade(config, "head")

        engine = create_engine(database_url)
        try:
            inspector = inspect(engine)
            tables = set(inspector.get_table_names())
            assert {
                "users",
                "companies",
                "projects",
                "daily_reports",
                "daily_report_progress",
                "action_item_history",
                "stripe_webhook_events",
                "project_baselines",
                "project_baseline_items",
                "actual_cost_entries",
                "schedule_dependencies",
                "project_baseline_dependencies",
            }.issubset(tables)
            baseline_item_columns = {column["name"] for column in inspector.get_columns("project_baseline_items")}
            assert {"estimated_duration", "is_milestone"}.issubset(baseline_item_columns)
            schedule_checks = {c["name"]: c["sqltext"] for c in inspector.get_check_constraints("schedule_dependencies")}
            baseline_checks = {c["name"]: c["sqltext"] for c in inspector.get_check_constraints("project_baseline_dependencies")}
            assert "ck_schedule_dependencies_relationship_type" in schedule_checks
            assert "SF" in schedule_checks["ck_schedule_dependencies_relationship_type"]
            assert "ck_project_baseline_dependencies_relationship_type" in baseline_checks
            assert "FF" in baseline_checks["ck_project_baseline_dependencies_relationship_type"]
            with engine.connect() as connection:
                revision = connection.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one()
            assert revision == "20261204_cpm_relationships"
        finally:
            engine.dispose()
