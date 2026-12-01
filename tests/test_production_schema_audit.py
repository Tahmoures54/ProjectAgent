from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine, text

from scripts.audit_production_schema import build_schema_report


def test_schema_audit_reports_matching_schema_without_mutating_database():
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()
    Table(
        "accounts",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("email", String(120), nullable=False),
    )
    metadata.create_all(engine)

    before = set(__import__("sqlalchemy").inspect(engine).get_table_names())
    report = build_schema_report(engine, metadata)
    after = set(__import__("sqlalchemy").inspect(engine).get_table_names())

    assert report["migration_state"] == "unversioned"
    assert report["missing_tables"] == []
    assert report["column_differences"] == {}
    assert report["table_and_column_schema_matches_metadata"] is True
    assert report["stamp_authorized"] is False
    assert before == after
    engine.dispose()


def test_schema_audit_detects_missing_and_unexpected_columns():
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()
    Table(
        "accounts",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("email", String(120), nullable=False),
        Column("display_name", String(80), nullable=True),
    )
    metadata.create_all(engine)

    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE accounts DROP COLUMN display_name"))
        connection.execute(text("ALTER TABLE accounts ADD COLUMN legacy_flag INTEGER"))

    report = build_schema_report(engine, metadata)
    diff = report["column_differences"]["accounts"]

    assert report["table_and_column_schema_matches_metadata"] is False
    assert diff["missing_columns"] == ["display_name"]
    assert diff["unexpected_columns"] == ["legacy_flag"]
    engine.dispose()


def test_schema_audit_detects_missing_application_tables():
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()
    Table("accounts", metadata, Column("id", Integer, primary_key=True))
    Table("projects", metadata, Column("id", Integer, primary_key=True))
    metadata.tables["accounts"].create(engine)

    report = build_schema_report(engine, metadata)

    assert report["missing_tables"] == ["projects"]
    assert report["table_and_column_schema_matches_metadata"] is False
    engine.dispose()
