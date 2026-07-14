from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic.config import Config
from patentpilot.adapters.persistence import initialize_persistence
from patentpilot.adapters.persistence.database import (
    create_session_factory,
    create_sqlite_engine,
    resolve_local_database_path,
)
from patentpilot.adapters.persistence.migrations import upgrade_database
from patentpilot.adapters.persistence.repository import SqlAlchemyUnitOfWorkFactory
from patentpilot.adapters.persistence.serialization import (
    canonical_model_json,
    deserialize_snapshot,
    payload_sha256,
)
from patentpilot.domain.generation_versions import LEGACY_GENERATION_VERSION_MANIFEST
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
        assert revision == "0002_generation_version_manifest"
        triggers = set(
            connection.scalars(text("SELECT name FROM sqlite_master WHERE type = 'trigger'")).all()
        )
    assert triggers == {
        "trg_generation_runs_provider_immutable",
        "trg_generation_runs_version_manifest_insert",
        "trg_generation_runs_versions_immutable",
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
            "0002_generation_version_manifest"
        )


def test_it_db_004_forward_upgrade_backfills_existing_runs_without_data_loss(
    tmp_path: Path,
) -> None:
    engine = create_sqlite_engine(
        "sqlite:///./local-data/SYNTH-CASE-version-upgrade.db",
        project_root=tmp_path,
    )
    case_id = str(uuid4())
    snapshot_id = str(uuid4())
    run_id = str(uuid4())
    finding_id = str(uuid4())
    artifact_id = str(uuid4())
    timestamp = "2026-07-14T00:00:00.000000Z"
    payload_json = '{"synthetic":"version-upgrade"}'
    payload_digest = payload_sha256(payload_json)
    artifact_digest = "a" * 64
    try:
        config = _alembic_config()
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "0001_local_persistence")
            connection.execute(
                text(
                    "INSERT INTO cases "
                    "(id, title, version, status, jurisdiction, document_language, strategy, "
                    "created_at_utc, updated_at_utc) VALUES "
                    "(:id, NULL, 1, 'ready', 'KR', 'ko', 'registrability_first', :ts, :ts)"
                ),
                {"id": case_id, "ts": timestamp},
            )
            connection.execute(
                text(
                    "INSERT INTO input_snapshots "
                    "(id, case_id, case_version, schema_version, payload_json, payload_sha256, "
                    "created_at_utc) VALUES "
                    "(:id, :case_id, 1, 'input-v1', :payload, :digest, :ts)"
                ),
                {
                    "id": snapshot_id,
                    "case_id": case_id,
                    "payload": payload_json,
                    "digest": payload_digest,
                    "ts": timestamp,
                },
            )
            connection.execute(
                text(
                    "INSERT INTO generation_runs "
                    "(id, case_id, snapshot_id, case_version, provider, status, "
                    "created_at_utc, updated_at_utc) VALUES "
                    "(:id, :case_id, :snapshot_id, 1, 'mock', 'exported', :ts, :ts)"
                ),
                {
                    "id": run_id,
                    "case_id": case_id,
                    "snapshot_id": snapshot_id,
                    "ts": timestamp,
                },
            )
            connection.execute(
                text(
                    "INSERT INTO validation_findings "
                    "(id, run_id, case_id, snapshot_id, case_version, ordinal, rule_id, "
                    "severity, field_path, code, safe_message, generation_blocked, "
                    "user_confirmation_required, created_at_utc) VALUES "
                    "(:id, :run_id, :case_id, :snapshot_id, 1, 0, 'SYNTH-RULE-001', "
                    "'low', '/invention_title', 'SYNTH-NOTICE', 'synthetic notice', "
                    "0, 0, :ts)"
                ),
                {
                    "id": finding_id,
                    "run_id": run_id,
                    "case_id": case_id,
                    "snapshot_id": snapshot_id,
                    "ts": timestamp,
                },
            )
            connection.execute(
                text(
                    "INSERT INTO document_artifacts "
                    "(id, run_id, case_id, snapshot_id, case_version, kind, status, "
                    "relative_path, sha256, error_code, created_at_utc, updated_at_utc) VALUES "
                    "(:id, :run_id, :case_id, :snapshot_id, 1, 'docx', 'completed', "
                    "'cases/SYNTH-VERSION-UPGRADE/draft.docx', :digest, NULL, :ts, :ts)"
                ),
                {
                    "id": artifact_id,
                    "run_id": run_id,
                    "case_id": case_id,
                    "snapshot_id": snapshot_id,
                    "digest": artifact_digest,
                    "ts": timestamp,
                },
            )
            before_rows = {
                "cases": dict(connection.execute(text("SELECT * FROM cases")).mappings().one()),
                "input_snapshots": dict(
                    connection.execute(text("SELECT * FROM input_snapshots")).mappings().one()
                ),
                "generation_runs": dict(
                    connection.execute(text("SELECT * FROM generation_runs")).mappings().one()
                ),
                "validation_findings": dict(
                    connection.execute(text("SELECT * FROM validation_findings")).mappings().one()
                ),
                "document_artifacts": dict(
                    connection.execute(text("SELECT * FROM document_artifacts")).mappings().one()
                ),
            }

        config = _alembic_config()
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")

        columns = {
            column["name"]: column for column in inspect(engine).get_columns("generation_runs")
        }
        for name in {
            "provider_version",
            "draft_template_version",
            "claim_template_version",
            "output_schema_version",
        }:
            assert columns[name]["nullable"] is False

        factory = SqlAlchemyUnitOfWorkFactory(create_session_factory(engine), engine)
        with factory() as unit_of_work:
            stored = unit_of_work.runs.get(UUID(run_id))
        assert stored is not None
        assert stored.run_id.hex == run_id.replace("-", "")
        assert stored.status.value == "exported"
        assert stored.version_manifest == LEGACY_GENERATION_VERSION_MANIFEST

        with engine.connect() as connection:
            after_rows = {
                "cases": dict(connection.execute(text("SELECT * FROM cases")).mappings().one()),
                "input_snapshots": dict(
                    connection.execute(text("SELECT * FROM input_snapshots")).mappings().one()
                ),
                "generation_runs": dict(
                    connection.execute(text("SELECT * FROM generation_runs")).mappings().one()
                ),
                "validation_findings": dict(
                    connection.execute(text("SELECT * FROM validation_findings")).mappings().one()
                ),
                "document_artifacts": dict(
                    connection.execute(text("SELECT * FROM document_artifacts")).mappings().one()
                ),
            }
            for table in (
                "cases",
                "input_snapshots",
                "validation_findings",
                "document_artifacts",
            ):
                assert after_rows[table] == before_rows[table]
            assert all(
                after_rows["generation_runs"][key] == value
                for key, value in before_rows["generation_runs"].items()
            )
            assert after_rows["input_snapshots"]["payload_json"] == payload_json
            assert after_rows["input_snapshots"]["payload_sha256"] == payload_digest
            assert after_rows["document_artifacts"]["sha256"] == artifact_digest
            assert connection.execute(text("PRAGMA foreign_key_check")).all() == []
            assert connection.scalar(text("SELECT COUNT(*) FROM cases")) == 1
            assert connection.scalar(text("SELECT COUNT(*) FROM input_snapshots")) == 1
            assert connection.scalar(text("SELECT COUNT(*) FROM generation_runs")) == 1
            assert connection.scalar(text("SELECT COUNT(*) FROM validation_findings")) == 1
            assert connection.scalar(text("SELECT COUNT(*) FROM document_artifacts")) == 1
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                "0002_generation_version_manifest"
            )
    finally:
        engine.dispose()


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
