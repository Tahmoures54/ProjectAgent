# tests/conftest.py
from __future__ import annotations

import os

import pytest

from pms_app import create_app
from pms_app.extensions import db


class TestConfig:
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = "test-secret-key"


@pytest.fixture(scope="session")
def app(tmp_path_factory: pytest.TempPathFactory):
    """Build an isolated test app; use PostgreSQL when CI explicitly provides it."""
    postgres_test_url = (os.getenv("POSTGRES_TEST_URL") or "").strip()

    original_database_url = os.environ.get("DATABASE_URL")
    if postgres_test_url:
        # Set the URL before app creation so every extension and engine is
        # initialized against PostgreSQL from the outset.
        os.environ["DATABASE_URL"] = postgres_test_url
    app = create_app(config_name="testing")
    if postgres_test_url:
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
    else:
        tmp_dir = tmp_path_factory.mktemp("pms_tests")
        db_path = tmp_dir / "test.db"
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path.as_posix()}"

    with app.app_context():
        import pms_app.models  # noqa: F401
        db.create_all()
        from pms_app.utils.security import ensure_rbac_seed
        ensure_rbac_seed()

    yield app

    with app.app_context():
        db.session.remove()
        if postgres_test_url:
            # The CI PostgreSQL service is disposable. Avoid SQLAlchemy's
            # dependency sorter here: companies/users have a deliberate FK cycle.
            db.engine.dispose()
        else:
            db.drop_all()
    if original_database_url is None:
        os.environ.pop("DATABASE_URL", None)
    else:
        os.environ["DATABASE_URL"] = original_database_url


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def runner(app):
    return app.test_cli_runner()


@pytest.fixture()
def db_session(app):
    """Session for model tests."""
    with app.app_context():
        try:
            yield db.session
        finally:
            db.session.rollback()
            db.session.remove()
