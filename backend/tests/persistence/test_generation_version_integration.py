from __future__ import annotations

from pathlib import Path
from typing import cast
from uuid import uuid4

from alembic.config import Config
from fastapi.testclient import TestClient
from patentpilot.adapters.documents import LocalArtifactStore
from patentpilot.adapters.persistence.database import (
    create_session_factory,
    create_sqlite_engine,
)
from patentpilot.adapters.persistence.repository import SqlAlchemyUnitOfWorkFactory
from patentpilot.adapters.persistence.serialization import (
    canonical_model_json,
    datetime_to_storage,
    payload_sha256,
)
from patentpilot.core.config import RuntimeSettings
from patentpilot.domain.generation_versions import LEGACY_GENERATION_VERSION_MANIFEST
from patentpilot.main import create_app
from patentpilot.ports.persistence import UnitOfWorkFactory
from sqlalchemy import text

from alembic import command

from .conftest import REPOSITORY_ROOT, synthetic_snapshot


def _alembic_config() -> Config:
    config = Config(str(REPOSITORY_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPOSITORY_ROOT / "alembic"))
    return config


def test_migrated_v1_sql_run_is_resolved_and_blocked_by_current_safety(
    tmp_path: Path,
) -> None:
    engine = create_sqlite_engine(
        "sqlite:///./local-data/SYNTH-CASE-v1-api-integration.db",
        project_root=tmp_path,
    )
    snapshot = synthetic_snapshot(title="합성 migrated v1 사건")
    run_id = uuid4()
    timestamp = datetime_to_storage(snapshot.created_at)
    payload = canonical_model_json(snapshot)
    config = _alembic_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0001_local_persistence")
        connection.execute(
            text(
                "INSERT INTO cases "
                "(id, title, version, status, jurisdiction, document_language, strategy, "
                "created_at_utc, updated_at_utc) VALUES "
                "(:id, :title, 1, 'ready', 'KR', 'ko', 'registrability_first', :ts, :ts)"
            ),
            {
                "id": str(snapshot.case_id),
                "title": snapshot.inputs.invention_title.value,
                "ts": timestamp,
            },
        )
        connection.execute(
            text(
                "INSERT INTO input_snapshots "
                "(id, case_id, case_version, schema_version, payload_json, payload_sha256, "
                "created_at_utc) VALUES "
                "(:id, :case_id, 1, 'input-v1', :payload, :digest, :ts)"
            ),
            {
                "id": str(snapshot.snapshot_id),
                "case_id": str(snapshot.case_id),
                "payload": payload,
                "digest": payload_sha256(payload),
                "ts": timestamp,
            },
        )
        connection.execute(
            text(
                "INSERT INTO generation_runs "
                "(id, case_id, snapshot_id, case_version, provider, status, "
                "created_at_utc, updated_at_utc) VALUES "
                "(:id, :case_id, :snapshot_id, 1, 'mock', 'validated', :ts, :ts)"
            ),
            {
                "id": str(run_id),
                "case_id": str(snapshot.case_id),
                "snapshot_id": str(snapshot.snapshot_id),
                "ts": timestamp,
            },
        )

    config = _alembic_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")

    factory = SqlAlchemyUnitOfWorkFactory(create_session_factory(engine), engine)
    artifact_root = tmp_path / "artifacts"
    artifact_root.mkdir()
    app = create_app(
        RuntimeSettings(env="test"),
        uow_factory=cast(UnitOfWorkFactory, factory),
        artifact_store=LocalArtifactStore(artifact_root),
    )
    try:
        with factory() as unit_of_work:
            stored = unit_of_work.runs.get(run_id)
        assert stored is not None
        assert stored.version_manifest == LEGACY_GENERATION_VERSION_MANIFEST

        with TestClient(app, base_url="http://127.0.0.1") as client:
            loaded = client.get(f"/api/v1/generations/{run_id}")
            exported = client.post(
                f"/api/v1/generations/{run_id}/artifacts/docx",
                json={},
                headers={"Origin": "http://127.0.0.1:5173"},
            )

        assert loaded.status_code == exported.status_code == 409
        assert loaded.json()["error"]["code"] == "GENERATION_FAILED"
        assert exported.json()["error"]["code"] == "GENERATION_FAILED"
        with factory() as unit_of_work:
            unchanged = unit_of_work.runs.get(run_id)
            artifact = unit_of_work.runs.get_artifact_for_run(run_id)
        assert unchanged is not None and unchanged.status.value == "validated"
        assert artifact is None
    finally:
        factory.dispose()
