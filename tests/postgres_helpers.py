from __future__ import annotations

from contextlib import contextmanager
from uuid import uuid4

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


@contextmanager
def isolated_postgres_schema(base_url: str):
    """Yield a PostgreSQL URL with a private search_path; never drop public."""
    schema = "pms_test_" + uuid4().hex[:16]
    admin_engine = create_engine(base_url)
    try:
        with admin_engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))

        base = make_url(base_url)
        query = dict(base.query)
        query["options"] = f"-csearch_path={schema}"
        isolated_url = base.set(query=query).render_as_string(hide_password=False)
        yield isolated_url
    finally:
        try:
            with admin_engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        finally:
            admin_engine.dispose()
