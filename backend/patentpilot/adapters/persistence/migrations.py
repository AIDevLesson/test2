"""Programmatic create-only migration bootstrap."""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from patentpilot.adapters.persistence.database import default_project_root
from sqlalchemy.engine import Engine

from alembic import command


def upgrade_database(engine: Engine, *, project_root: Path | None = None) -> None:
    root = (project_root or default_project_root()).absolute()
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
