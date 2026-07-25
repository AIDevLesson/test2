from __future__ import annotations

from pathlib import Path
from typing import cast

from fastapi.testclient import TestClient
from patentpilot.adapters.documents import LocalArtifactStore
from patentpilot.adapters.persistence import initialize_persistence
from patentpilot.core.config import RuntimeSettings
from patentpilot.main import create_app
from patentpilot.ports.persistence import UnitOfWorkFactory

STATE_HEADERS = {"Origin": "http://127.0.0.1:5173"}


def test_case_and_pending_run_api_use_the_real_sqlite_adapter(tmp_path: Path) -> None:
    factory = initialize_persistence(
        "sqlite:///./local-data/patentpilot.db",
        project_root=tmp_path,
    )
    (tmp_path / "artifacts").mkdir()
    app = create_app(
        RuntimeSettings(env="test"),
        uow_factory=cast(UnitOfWorkFactory, factory),
        artifact_store=LocalArtifactStore(tmp_path / "artifacts"),
    )
    try:
        with TestClient(app, base_url="http://127.0.0.1") as client:
            ready_inputs = {
                "invention_type": "composition",
                "technical_field": "Synthetic OLED technical field",
                "invention_idea": "Synthetic OLED invention idea",
                "problem": "Synthetic OLED problem",
                "solution": "Synthetic OLED solution",
                "inventive_features": ["Synthetic OLED feature"],
            }
            created = client.post(
                "/api/v1/cases",
                json={"inputs": ready_inputs},
                headers=STATE_HEADERS,
            )
            assert created.status_code == 201
            case_id = created.json()["case"]["case_id"]

            updated_inputs = {**ready_inputs, "invention_title": "Synthetic OLED update"}
            updated = client.patch(
                f"/api/v1/cases/{case_id}",
                json={"expected_version": 1, "inputs": updated_inputs},
                headers=STATE_HEADERS,
            )
            assert updated.status_code == 200
            assert updated.json()["case"]["version"] == 2

            stale = client.patch(
                f"/api/v1/cases/{case_id}",
                json={"expected_version": 1, "inputs": ready_inputs},
                headers=STATE_HEADERS,
            )
            assert stale.status_code == 409
            assert stale.json()["error"]["code"] == "CASE_VERSION_CONFLICT"

            requested = client.post(
                f"/api/v1/cases/{case_id}/generations",
                json={"expected_version": 2},
                headers=STATE_HEADERS,
            )
            assert requested.status_code == 202
            assert requested.json()["status"] == "validated"
            assert requested.json()["draft"]["claims"]

            retrieved = client.get(f"/api/v1/generations/{requested.json()['run_id']}")
            assert retrieved.status_code == 200
            assert retrieved.json() == requested.json()

            artifact = client.post(
                f"/api/v1/generations/{requested.json()['run_id']}/artifacts/docx",
                json={},
                headers=STATE_HEADERS,
            )
            assert artifact.status_code == 201
            downloaded = client.get(artifact.json()["download_path"])
            assert downloaded.status_code == 200
            assert downloaded.content.startswith(b"PK")
    finally:
        factory.dispose()

    assert (tmp_path / "local-data" / "patentpilot.db").is_file()
