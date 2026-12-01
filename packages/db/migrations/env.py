"""Alembic environment with a non-secret SQLite fallback for CI fixtures."""

from __future__ import annotations

import os

from alembic import context
import sqlalchemy as sa
from sqlalchemy import engine_from_config, pool


config = context.config
database_url = (os.environ.get("DATABASE_URL") or "sqlite:///:memory:").strip()
config.set_main_option("sqlalchemy.url", database_url)
target_metadata = None


def prepare_version_table(connection) -> None:
    """Existing revision IDs exceed Alembic's default VARCHAR(32).

    SQLite never enforced that width, hiding the problem in local fixtures.
    Run under the same exclusive migration transaction as the revisions.
    """
    if connection.dialect.name != "postgresql":
        return
    table = sa.Table("alembic_version", sa.MetaData(),
        sa.Column("version_num", sa.String(128), nullable=False, primary_key=True))
    table.create(connection, checkfirst=True)
    column = next(c for c in sa.inspect(connection).get_columns("alembic_version") if c["name"] == "version_num")
    width = getattr(column["type"], "length", None)
    if width is not None and width < 128:
        connection.exec_driver_sql("ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(128)")


def run_migrations_offline() -> None:
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    supplied_connection = config.attributes.get("connection")
    if supplied_connection is not None:
        prepare_version_table(supplied_connection)
        context.configure(connection=supplied_connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
        return
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.begin() as connection:
        prepare_version_table(connection)
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
