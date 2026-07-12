from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from alembic.config import Config
from patentpilot.adapters.persistence import initialize_persistence
from patentpilot.adapters.persistence.database import (
    create_sqlite_engine,
    resolve_local_database_path,
)
from patentpilot.adapters.persistence.migrations import upgrade_database
from patentpilot.adapters.persistence.serialization import (
    canonical_model_json,
    deserialize_snapshot,
    payload_sha256,
)
from patentpilot.ports.persistence import PersistenceIntegrityError
from sqlalchemy import inspect, text

from alembic import command

from .conftest import REPOSITORY_ROOT, PersistenceHarness, synthetic_snapshot


def _alembic_config() -> Config:
    config = Config(str(REPOSITORY_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPOSITORY_ROOT / "alembic"))
    return config


def test_it_db_001_create_only_upgrade_is_repeatable(
    persistence_harness: PersistenceHarness,
) -> None:
    engine = persistence_harness.engine
    expected = {
        "alembic_version",
        "cases",
        "document_artifacts",
        "generation_runs",
        "input_snapshots",
        "validation_findings",
    }
    assert set(inspect(engine).get_table_names()) == expected

    upgrade_database(engine, project_root=REPOSITORY_ROOT)

    assert set(inspect(engine).get_table_names()) == expected
    with engine.connect() as connection:
        assert connection.scalar(text("PRAGMA foreign_keys")) == 1
        assert connection.scalar(text("PRAGMA busy_timeout")) == 5000
        revision = connection.scalar(text("SELECT version_num FROM alembic_version"))
        assert revision == "0001_local_persistence"
        triggers = set(
            connection.scalars(text("SELECT name FROM sqlite_master WHERE type = 'trigger'")).all()
        )
    assert triggers == {
        "trg_input_snapshots_no_delete",
        "trg_input_snapshots_no_update",
    }


def test_it_db_001_destructive_downgrade_fails_without_schema_loss(
    persistence_harness: PersistenceHarness,
) -> None:
    config = _alembic_config()
    with pytest.raises(RuntimeError, match="Destructive database downgrade is disabled"):
        with persistence_harness.engine.begin() as connection:
            config.attributes["connection"] = connection
            command.downgrade(config, "base")

    assert "input_snapshots" in inspect(persistence_harness.engine).get_table_names()
    with persistence_harness.engine.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
            "0001_local_persistence"
        )


@pytest.mark.parametrize(
    "database_url",
    [
        "sqlite:///../escape.db",
        "sqlite:///./local-data/a/../escape.db",
        "sqlite:///:memory:",
        "sqlite:///file:local-data/escape.db",
        "sqlite:///./local-data/escape.db?mode=memory",
        "postgresql://localhost/patentpilot",
        "sqlite:////outside/patentpilot.db",
        "sqlite://///server/share/patentpilot.db",
        "sqlite:///C:/outside/patentpilot.db",
    ],
)
def test_database_path_rejects_nonlocal_or_ambiguous_urls(
    tmp_path: Path, database_url: str
) -> None:
    with pytest.raises(PersistenceIntegrityError):
        resolve_local_database_path(database_url, project_root=tmp_path)


def test_database_path_resolves_absolute_below_local_data(tmp_path: Path) -> None:
    path = resolve_local_database_path(
        "sqlite:///./local-data/SYNTH-CASE-safe.sqlite3", project_root=tmp_path
    )

    assert path.is_absolute()
    assert path == tmp_path / "local-data" / "SYNTH-CASE-safe.sqlite3"
    assert not path.exists()


def test_database_path_rejects_existing_symlink_component(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "local-data"
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:
        pytest.skip("The test environment cannot create a directory symlink.")

    with pytest.raises(PersistenceIntegrityError):
        resolve_local_database_path(
            "sqlite:///./local-data/SYNTH-CASE-link.db", project_root=tmp_path
        )


def test_database_path_rejects_simulated_windows_junction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    local_data = tmp_path / "local-data"
    local_data.mkdir()
    original = Path.is_junction

    def simulated_is_junction(path: Path) -> bool:
        return path == local_data or original(path)

    monkeypatch.setattr(Path, "is_junction", simulated_is_junction)
    with pytest.raises(PersistenceIntegrityError):
        resolve_local_database_path(
            "sqlite:///./local-data/SYNTH-CASE-junction.db", project_root=tmp_path
        )


def test_database_path_rejects_simulated_dangling_windows_junction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    local_data = tmp_path / "local-data"
    assert not local_data.exists()
    original = Path.is_junction

    def simulated_is_junction(path: Path) -> bool:
        return path == local_data or original(path)

    monkeypatch.setattr(Path, "is_junction", simulated_is_junction)
    with pytest.raises(PersistenceIntegrityError):
        resolve_local_database_path(
            "sqlite:///./local-data/SYNTH-CASE-dangling-junction.db",
            project_root=tmp_path,
        )


def test_snapshot_deserialization_rejects_noncanonical_json() -> None:
    snapshot = synthetic_snapshot()
    canonical = canonical_model_json(snapshot)
    noncanonical = json.dumps(json.loads(canonical), ensure_ascii=False, indent=2)

    with pytest.raises(PersistenceIntegrityError):
        deserialize_snapshot(noncanonical, payload_sha256(noncanonical))


def test_initialize_uses_custom_root_only_for_database_location(tmp_path: Path) -> None:
    factory = initialize_persistence(
        "sqlite:///./local-data/SYNTH-CASE-bootstrap.db", project_root=tmp_path
    )
    try:
        assert factory.engine.url.database == str(
            tmp_path / "local-data" / "SYNTH-CASE-bootstrap.db"
        )
        assert "cases" in inspect(factory.engine).get_table_names()
        assert not (tmp_path / "alembic.ini").exists()
    finally:
        factory.dispose()


def test_engine_hides_parameters_and_enables_foreign_keys_on_each_connection(
    tmp_path: Path,
) -> None:
    engine = create_sqlite_engine(
        "sqlite:///./local-data/SYNTH-CASE-engine.db", project_root=tmp_path
    )
    try:
        assert engine.hide_parameters is True
        for _ in range(2):
            with engine.connect() as connection:
                assert connection.scalar(text("PRAGMA foreign_keys")) == 1
                assert connection.scalar(text("PRAGMA busy_timeout")) == 5000
    finally:
        engine.dispose()
