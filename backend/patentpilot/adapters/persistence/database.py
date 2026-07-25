"""Safe SQLite path resolution and SQLAlchemy engine construction."""

from __future__ import annotations

import os
import stat
from collections.abc import Iterator
from pathlib import Path

from patentpilot.ports.persistence import PersistenceIntegrityError
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

SQLITE_SUFFIXES = frozenset({".db", ".sqlite", ".sqlite3"})


def default_project_root() -> Path:
    return Path(__file__).absolute().parents[4]


def _is_reparse_or_link(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junction = getattr(path, "is_junction", None)
    if callable(is_junction) and bool(is_junction()):
        return True
    try:
        attributes = getattr(path.lstat(), "st_file_attributes", 0)
    except OSError:
        return False
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(reparse_flag and attributes & reparse_flag)


def _path_chain(root: Path, target: Path) -> Iterator[Path]:
    yield root
    relative = target.relative_to(root)
    current = root
    for part in relative.parts:
        current /= part
        yield current


def _reject_existing_reparse_points(root: Path, target: Path) -> None:
    for candidate in _path_chain(root, target):
        if _is_reparse_or_link(candidate):
            raise PersistenceIntegrityError()


def resolve_local_database_path(
    database_url: str,
    *,
    project_root: Path | None = None,
) -> Path:
    """Return an absolute SQLite file below a non-reparse local-data root."""

    try:
        url = make_url(database_url)
    except (TypeError, ValueError):
        raise PersistenceIntegrityError() from None
    if (
        url.drivername != "sqlite"
        or url.username is not None
        or url.password is not None
        or url.host is not None
        or url.port is not None
        or bool(url.query)
        or not url.database
        or url.database == ":memory:"
    ):
        raise PersistenceIntegrityError()

    root_input = project_root or default_project_root()
    root = Path(os.path.abspath(root_input))
    if not root.exists() or not root.is_dir() or _is_reparse_or_link(root):
        raise PersistenceIntegrityError()

    allowed_root = Path(os.path.abspath(root / "local-data"))
    raw_database = Path(url.database)
    raw_text = url.database.replace("\\", "/")
    if (
        ".." in raw_database.parts
        or raw_text.lower().startswith("file:")
        or raw_text.startswith("//")
    ):
        raise PersistenceIntegrityError()
    candidate = (
        Path(os.path.abspath(raw_database))
        if raw_database.is_absolute()
        else Path(os.path.abspath(root / raw_database))
    )
    try:
        candidate.relative_to(allowed_root)
    except ValueError:
        raise PersistenceIntegrityError() from None
    if candidate == allowed_root or candidate.suffix.lower() not in SQLITE_SUFFIXES:
        raise PersistenceIntegrityError()

    _reject_existing_reparse_points(root, candidate)
    if candidate.exists() and not candidate.is_file():
        raise PersistenceIntegrityError()
    return candidate


def prepare_local_database_path(
    database_url: str,
    *,
    project_root: Path | None = None,
) -> Path:
    path = resolve_local_database_path(database_url, project_root=project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    root = Path(os.path.abspath(project_root or default_project_root()))
    _reject_existing_reparse_points(root, path)
    return path


def _absolute_sqlite_url(database_path: Path) -> URL:
    return URL.create("sqlite", database=str(database_path))


def create_sqlite_engine(
    database_url: str,
    *,
    project_root: Path | None = None,
) -> Engine:
    database_path = prepare_local_database_path(database_url, project_root=project_root)
    engine = create_engine(
        _absolute_sqlite_url(database_path),
        connect_args={"check_same_thread": False, "timeout": 5.0},
        echo=False,
        hide_parameters=True,
        pool_pre_ping=True,
    )

    @event.listens_for(engine, "connect")
    def configure_sqlite_connection(dbapi_connection: object, connection_record: object) -> None:
        del connection_record
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        try:
            cursor.execute("PRAGMA foreign_keys = ON")
            cursor.execute("PRAGMA busy_timeout = 5000")
            cursor.execute("PRAGMA foreign_keys")
            result = cursor.fetchone()
            if result != (1,):
                raise PersistenceIntegrityError()
        finally:
            cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(
        bind=engine,
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
    )
