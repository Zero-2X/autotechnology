"""Opt-in real PostgreSQL checks. Never read the deployment DATABASE_URL."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest


def pytest_addoption(parser):
    parser.addoption("--postgres-config", help="Explicit loopback test connection JSON; never a production URL")


@pytest.fixture
def pg(request):
    source = request.config.getoption("--postgres-config")
    if source is None:
        pytest.skip("real PostgreSQL requires explicit --postgres-config")
    try:
        import psycopg
        from psycopg import sql
        config = json.loads(Path(source).read_text(encoding="utf-8"))
        if config.get("host") not in {"127.0.0.1", "::1"}:
            raise ValueError("loopback required")
        admin = psycopg.connect(**config, autocommit=True, connect_timeout=5)
    except Exception as exc:
        pytest.fail(f"explicit PostgreSQL setup failed ({type(exc).__name__}); no fallback", pytrace=False)
    schema = "g01_test_" + uuid4().hex
    connections = []

    class Database:
        config_path = str(Path(source).resolve())

        def connect(self):
            conn = psycopg.connect(**config, connect_timeout=5,
                options=f"-c search_path={schema} -c lock_timeout=1500 -c statement_timeout=10000")
            connections.append(conn)
            return conn

        def bootstrap(self):
            import sqlalchemy as sa
            from scripts.bootstrap_foundation_db import bootstrap
            engine = sa.create_engine("postgresql+psycopg://", creator=self.connect)
            try:
                with engine.begin() as conn:
                    bootstrap(conn)
            finally:
                engine.dispose()

    db = Database()
    db.schema, db.admin = schema, admin
    try:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        yield db
    finally:
        for conn in connections:
            conn.close()
        # Only the random schema created above may be dropped.
        admin.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema)))
        admin.close()
