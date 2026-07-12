"""Online-only, SQLite-only Alembic environment."""

from __future__ import annotations

from logging.config import fileConfig
from pathlib import Path

from patentpilot.adapters.persistence.database import create_sqlite_engine
from patentpilot.adapters.persistence.models import PersistenceBase
from patentpilot.ports.persistence import PersistenceIntegrityError
from sqlalchemy.engine import Connection

from alembic import context

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = PersistenceBase.metadata


def _configure(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        transaction_per_migration=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    injected_connection = config.attributes.get("connection")
    if injected_connection is not None:
        if not isinstance(injected_connection, Connection):
            raise PersistenceIntegrityError()
        _configure(injected_connection)
        return

    database_url = config.get_main_option("sqlalchemy.url")
    project_root = Path(config.config_file_name or "alembic.ini").absolute().parent
    engine = create_sqlite_engine(database_url, project_root=project_root)
    try:
        with engine.connect() as connection:
            _configure(connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    raise PersistenceIntegrityError()
run_migrations_online()
