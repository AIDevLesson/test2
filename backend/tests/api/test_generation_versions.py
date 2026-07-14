from __future__ import annotations

from dataclasses import replace
from io import BytesIO
from typing import Any, cast
from uuid import UUID

import pytest
from docx import Document
from fastapi import FastAPI
from fastapi.testclient import TestClient
from patentpilot.application.services import ApplicationServices
from patentpilot.domain import RunStatus
from patentpilot.domain.generation_versions import (
    CURRENT_GENERATION_VERSION_MANIFEST,
    LEGACY_GENERATION_VERSION_MANIFEST,
    GenerationVersionManifest,
)


def _inputs(*, title: str = "합성 버전 고정 발명", smiles: str | None = None) -> dict[str, object]:
    values: dict[str, object] = {
        "invention_title": title,
        "invention_type": "composition",
        "technical_field": "합성 OLED 버전 고정 기술분야",
        "invention_idea": "합성 버전 고정 발명 아이디어",
        "problem": "합성 버전 고정 해결과제",
        "solution": "합성 버전 고정 해결수단",
        "inventive_features": ["합성 버전 고정 특징"],
    }
    if smiles is not None:
        values["structure"] = {"smiles": smiles}
    return values


def _create_and_generate(
    client: TestClient,
    state_headers: dict[str, str],
    *,
    title: str = "합성 버전 고정 발명",
    smiles: str | None = None,
) -> dict[str, object]:
    created = client.post(
        "/api/v1/cases",
        json={"inputs": _inputs(title=title, smiles=smiles)},
        headers=state_headers,
    )
    assert created.status_code == 201
    generated = client.post(
        f"/api/v1/cases/{created.json()['case']['case_id']}/generations",
        json={"expected_version": 1},
        headers=state_headers,
    )
    assert generated.status_code == 202
    return cast(dict[str, object], generated.json())


def _set_manifest(uow_factory: Any, run_id: UUID, manifest: GenerationVersionManifest) -> None:
    current = uow_factory.store.runs[run_id]
    uow_factory.store.runs[run_id] = replace(
        current,
        provider=manifest.provider,
        provider_version=manifest.provider_version,
        draft_template_version=manifest.draft_template_version,
        claim_template_version=manifest.claim_template_version,
        output_schema_version=manifest.output_schema_version,
    )


def _services(client: TestClient) -> ApplicationServices:
    services = cast(FastAPI, client.app).state.application_services
    assert isinstance(services, ApplicationServices)
    return services


def _claim_section(content: bytes) -> str:
    paragraphs = [paragraph.text for paragraph in Document(BytesIO(content)).paragraphs]
    heading = paragraphs.index("청구항 초안용 근거 골격(법률 문장화 전)")
    return "\n".join(paragraphs[heading + 1 :])


def test_get_uses_current_profile_and_blocks_unsafe_persisted_v1(
    client: TestClient,
    state_headers: dict[str, str],
    uow_factory: Any,
) -> None:
    generated = _create_and_generate(client, state_headers)
    run_id = UUID(str(generated["run_id"]))
    services = _services(client)

    current = services.generations.get(run_id)
    assert current.run.version_manifest == CURRENT_GENERATION_VERSION_MANIFEST
    assert current.draft is not None
    assert current.draft.claims[0].text.startswith(
        "독립항 근거 골격(법률 문장화 전) — 발명 유형: 조성물"
    )

    _set_manifest(uow_factory, run_id, LEGACY_GENERATION_VERSION_MANIFEST)
    first_legacy = client.get(f"/api/v1/generations/{run_id}")
    second_legacy = client.get(f"/api/v1/generations/{run_id}")
    assert first_legacy.status_code == second_legacy.status_code == 409
    assert first_legacy.json()["error"]["code"] == "GENERATION_FAILED"
    assert second_legacy.json() == first_legacy.json()
    assert uow_factory.store.runs[run_id].status is RunStatus.VALIDATED


def test_v1_docx_is_blocked_and_v2_docx_reuses_the_pinned_artifact(
    client: TestClient,
    state_headers: dict[str, str],
    uow_factory: Any,
) -> None:
    legacy_run = _create_and_generate(client, state_headers, title="합성 legacy 사건")
    current_run = _create_and_generate(client, state_headers, title="합성 current 사건")
    legacy_run_id = UUID(str(legacy_run["run_id"]))
    _set_manifest(uow_factory, legacy_run_id, LEGACY_GENERATION_VERSION_MANIFEST)

    legacy_artifact = client.post(
        f"/api/v1/generations/{legacy_run_id}/artifacts/docx",
        json={},
        headers=state_headers,
    )
    current_artifact = client.post(
        f"/api/v1/generations/{current_run['run_id']}/artifacts/docx",
        json={},
        headers=state_headers,
    )
    assert legacy_artifact.status_code == 409
    assert legacy_artifact.json()["error"]["code"] == "GENERATION_FAILED"
    assert current_artifact.status_code == 201

    current_bytes = client.get(current_artifact.json()["download_path"]).content
    current_claims = _claim_section(current_bytes)
    assert "독립항 근거 골격(법률 문장화 전) — 발명 유형: 조성물" in current_claims

    repeated = client.post(
        f"/api/v1/generations/{current_run['run_id']}/artifacts/docx",
        json={},
        headers=state_headers,
    )
    assert repeated.status_code == 201
    assert repeated.json()["artifact_id"] == current_artifact.json()["artifact_id"]
    assert client.get(repeated.json()["download_path"]).content == current_bytes
    assert uow_factory.store.runs[legacy_run_id].status is RunStatus.VALIDATED


@pytest.mark.parametrize(
    "corrupt_fields",
    [
        {"provider_version": "mock-provider-unknown"},
        {"provider_version": "mock-provider-v1"},
    ],
    ids=("unknown", "mixed-v1-v2"),
)
def test_unknown_or_mixed_manifest_fails_closed_without_artifact_or_state_change(
    client: TestClient,
    state_headers: dict[str, str],
    uow_factory: Any,
    corrupt_fields: dict[str, str],
) -> None:
    generated = _create_and_generate(client, state_headers)
    run_id = UUID(str(generated["run_id"]))
    current = uow_factory.store.runs[run_id]
    uow_factory.store.runs[run_id] = replace(current, **corrupt_fields)

    loaded = client.get(f"/api/v1/generations/{run_id}")
    exported = client.post(
        f"/api/v1/generations/{run_id}/artifacts/docx",
        json={},
        headers=state_headers,
    )

    assert loaded.status_code == exported.status_code == 409
    assert loaded.json()["error"]["code"] == "GENERATION_VERSION_UNSUPPORTED"
    assert exported.json()["error"]["code"] == "GENERATION_VERSION_UNSUPPORTED"
    assert uow_factory.store.runs[run_id].status is RunStatus.VALIDATED
    assert uow_factory.store.artifacts == {}


def test_unsafe_legacy_optional_structure_fails_without_artifact_or_state_change(
    client: TestClient,
    state_headers: dict[str, str],
    uow_factory: Any,
) -> None:
    generated = _create_and_generate(client, state_headers, smiles="CCO")
    run_id = UUID(str(generated["run_id"]))
    _set_manifest(uow_factory, run_id, LEGACY_GENERATION_VERSION_MANIFEST)

    loaded = client.get(f"/api/v1/generations/{run_id}")
    exported = client.post(
        f"/api/v1/generations/{run_id}/artifacts/docx",
        json={},
        headers=state_headers,
    )

    assert loaded.status_code == exported.status_code == 409
    assert loaded.json()["error"]["code"] == "GENERATION_FAILED"
    assert exported.json()["error"]["code"] == "GENERATION_FAILED"
    assert uow_factory.store.runs[run_id].status is RunStatus.VALIDATED
    assert uow_factory.store.artifacts == {}


@pytest.mark.parametrize(
    ("corruption", "expected_code"),
    [("unknown", "GENERATION_VERSION_UNSUPPORTED"), ("unsafe-v1", "GENERATION_FAILED")],
)
def test_existing_artifact_is_preserved_but_blocked_for_unknown_or_unsafe_manifest(
    client: TestClient,
    state_headers: dict[str, str],
    uow_factory: Any,
    corruption: str,
    expected_code: str,
) -> None:
    generated = _create_and_generate(client, state_headers)
    run_id = UUID(str(generated["run_id"]))
    artifact = client.post(
        f"/api/v1/generations/{run_id}/artifacts/docx",
        json={},
        headers=state_headers,
    )
    assert artifact.status_code == 201
    original_bytes = client.get(artifact.json()["download_path"]).content
    artifact_id = UUID(artifact.json()["artifact_id"])
    original_metadata = uow_factory.store.artifacts[artifact_id]
    current = uow_factory.store.runs[run_id]
    if corruption == "unknown":
        uow_factory.store.runs[run_id] = replace(
            current,
            provider_version="mock-provider-unknown",
        )
    else:
        _set_manifest(uow_factory, run_id, LEGACY_GENERATION_VERSION_MANIFEST)

    repeated = client.post(
        f"/api/v1/generations/{run_id}/artifacts/docx",
        json={},
        headers=state_headers,
    )
    blocked_download = client.get(artifact.json()["download_path"])
    assert repeated.status_code == blocked_download.status_code == 409
    assert repeated.json()["error"]["code"] == expected_code
    assert blocked_download.json()["error"]["code"] == expected_code
    assert len(uow_factory.store.artifacts) == 1
    assert uow_factory.store.artifacts[artifact_id] == original_metadata

    _set_manifest(uow_factory, run_id, CURRENT_GENERATION_VERSION_MANIFEST)
    restored_download = client.get(artifact.json()["download_path"])
    assert restored_download.status_code == 200
    assert restored_download.content == original_bytes
