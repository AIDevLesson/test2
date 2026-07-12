"""Public bootstrap for the approved local SQLite persistence adapter."""

from __future__ import annotations

from pathlib import Path

from patentpilot.adapters.persistence.database import (
    create_session_factory,
    create_sqlite_engine,
    default_project_root,
    resolve_local_database_path,
)
from patentpilot.adapters.persistence.migrations import upgrade_database
from patentpilot.adapters.persistence.repository import (
    SqlAlchemyCaseRepository,
    SqlAlchemyGenerationRunRepository,
    SqlAlchemyUnitOfWork,
    SqlAlchemyUnitOfWorkFactory,
)


def initialize_persistence(
    database_url: str,
    *,
    project_root: Path | None = None,
) -> SqlAlchemyUnitOfWorkFactory:
    """Create the DB under project_root, using bundled migrations from the repo."""

    root = (project_root or default_project_root()).absolute()
    engine = create_sqlite_engine(database_url, project_root=root)
    try:
        upgrade_database(engine, project_root=default_project_root())
        return SqlAlchemyUnitOfWorkFactory(create_session_factory(engine), engine)
    except BaseException:
        engine.dispose()
        raise


__all__ = [
    "SqlAlchemyCaseRepository",
    "SqlAlchemyGenerationRunRepository",
    "SqlAlchemyUnitOfWork",
    "SqlAlchemyUnitOfWorkFactory",
    "initialize_persistence",
    "resolve_local_database_path",
]
