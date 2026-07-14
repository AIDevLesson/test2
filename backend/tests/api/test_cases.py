from __future__ import annotations

from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from patentpilot.application.generation_profiles import (
    GenerationPipeline,
    GenerationProfileRegistry,
)
from patentpilot.application.services import ApplicationServices
from patentpilot.domain import DraftBundle, InputFieldReference, InputSnapshot, RunStatus
from patentpilot.domain.generation_versions import CURRENT_GENERATION_VERSION_MANIFEST


class ExplodingDraftProvider:
    version_manifest = CURRENT_GENERATION_VERSION_MANIFEST

    def generate(self, snapshot: InputSnapshot, *, run_id: UUID) -> DraftBundle:
        del snapshot, run_id
        raise RuntimeError("synthetic internal provider failure")


def _ready_inputs(title: str = "합성 OLED 조성물") -> dict[str, object]:
    return {
        "invention_title": title,
        "invention_type": "composition",
        "technical_field": "합성 OLED 조성물 기술분야",
        "invention_idea": "합성 조성물 발명 아이디어",
        "problem": "합성 문제 정의",
        "solution": "합성 해결수단",
        "inventive_features": ["합성 발명 특징"],
    }


def _claim_structure_references(bundle: DraftBundle) -> tuple[InputFieldReference, ...]:
    reference_groups = (
        *(
            tuple(limitation.support_references)
            for claim in bundle.claims
            for limitation in claim.limitations
        ),
        *(
            tuple(limitation.provenance.source_references)
            for claim in bundle.claims
            for limitation in claim.limitations
        ),
        *(tuple(claim.provenance.source_references) for claim in bundle.claims),
        tuple(bundle.blocks[-1].provenance.source_references),
        *(
            tuple(assertion.provenance.source_references)
            for assertion in bundle.blocks[-1].assertions
        ),
    )
    return tuple(
        reference
        for references in reference_groups
        for reference in references
        if isinstance(reference, InputFieldReference)
        and reference.field_path == "/representative_smiles"
    )


def test_partial_case_create_list_detail_and_full_replacement_update(
    client: TestClient,
    state_headers: dict[str, str],
) -> None:
    created = client.post(
        "/api/v1/cases",
        json={"inputs": {"invention_title": "교체 전 합성 제목"}},
        headers=state_headers,
    )

    assert created.status_code == 201
    created_body = created.json()
    case_id = created_body["case"]["case_id"]
    first_snapshot_id = created_body["latest_snapshot"]["snapshot_id"]
    assert created_body["case"]["version"] == 1
    assert created_body["case"]["status"] == "draft"
    assert created_body["latest_snapshot"]["inputs"]["invention_title"] == "교체 전 합성 제목"
    assert created_body["readiness"]["can_generate"] is False
    assert "provenance" not in str(created_body)
    assert "value_sha256" not in str(created_body)

    listed = client.get("/api/v1/cases")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert "latest_snapshot" not in listed.json()["items"][0]
    assert "inputs" not in listed.json()["items"][0]

    detail = client.get(f"/api/v1/cases/{case_id}")
    assert detail.status_code == 200
    assert detail.json() == created_body

    updated = client.patch(
        f"/api/v1/cases/{case_id}",
        json={"expected_version": 1, "inputs": {}},
        headers=state_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["case"]["version"] == 2
    assert updated.json()["case"]["invention_title"] is None
    assert updated.json()["latest_snapshot"]["inputs"]["invention_title"] is None
    assert updated.json()["latest_snapshot"]["snapshot_id"] != first_snapshot_id

    stale = client.patch(
        f"/api/v1/cases/{case_id}",
        json={"expected_version": 1, "inputs": _ready_inputs()},
        headers=state_headers,
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "CASE_VERSION_CONFLICT"


def test_ready_case_generates_validated_draft_and_downloadable_docx(
    client: TestClient,
    state_headers: dict[str, str],
) -> None:
    created = client.post(
        "/api/v1/cases",
        json={"inputs": _ready_inputs()},
        headers=state_headers,
    )
    case_id = created.json()["case"]["case_id"]
    snapshot_id = created.json()["latest_snapshot"]["snapshot_id"]
    assert created.json()["case"]["status"] == "ready"

    requested = client.post(
        f"/api/v1/cases/{case_id}/generations",
        json={"expected_version": 1},
        headers=state_headers,
    )
    assert requested.status_code == 202
    body = requested.json()
    assert body["case_id"] == case_id
    assert body["snapshot_id"] == snapshot_id
    assert body["case_version"] == 1
    assert body["provider"] == "mock"
    assert body["status"] == "validated"
    assert len(body["draft"]["blocks"]) == 8
    assert body["draft"]["blocks"][1]["content"] == (
        "사용자 제공 기술분야\n합성 OLED 조성물 기술분야"
    )
    assert body["draft"]["blocks"][4]["content"] == "\n".join(
        (
            "사용자 제공 발명 아이디어",
            "합성 조성물 발명 아이디어",
            "사용자 제공 해결수단",
            "합성 해결수단",
            "사용자 제공 핵심 발명 특징",
            "합성 발명 특징",
        )
    )
    assert body["draft"]["claims"] == [
        {
            "number": 1,
            "parent_number": None,
            "text": "독립항 근거 골격(법률 문장화 전) — 발명 유형: 조성물\n합성 해결수단",
        },
        {
            "number": 2,
            "parent_number": 1,
            "text": "합성 발명 특징",
        },
    ]
    assert body["draft"]["review_required"] is True
    assert body["draft"]["prior_art_status"] == "not_searched"
    assert set(body) == {
        "run_id",
        "case_id",
        "snapshot_id",
        "case_version",
        "provider",
        "status",
        "created_at",
        "updated_at",
        "draft",
    }

    retrieved = client.get(f"/api/v1/generations/{body['run_id']}")
    assert retrieved.status_code == 200
    assert retrieved.json() == body

    artifact = client.post(
        f"/api/v1/generations/{body['run_id']}/artifacts/docx",
        json={},
        headers=state_headers,
    )
    assert artifact.status_code == 201
    assert artifact.json()["status"] == "completed"
    downloaded = client.get(artifact.json()["download_path"])
    assert downloaded.status_code == 200
    assert downloaded.content.startswith(b"PK")
    assert downloaded.headers["content-disposition"].startswith("attachment; filename=")
    assert downloaded.headers["x-content-type-options"] == "nosniff"

    exported = client.get(f"/api/v1/generations/{body['run_id']}")
    assert exported.status_code == 200
    assert exported.json()["status"] == "exported"
    assert exported.json()["draft"] == body["draft"]


def test_unexpected_provider_failure_closes_the_pending_run(
    client: TestClient,
    state_headers: dict[str, str],
    uow_factory: Any,
    monkeypatch: Any,
) -> None:
    created = client.post(
        "/api/v1/cases",
        json={"inputs": _ready_inputs()},
        headers=state_headers,
    )
    case_id = created.json()["case"]["case_id"]
    services = cast(FastAPI, client.app).state.application_services
    assert isinstance(services, ApplicationServices)
    current = services.generations._profiles.current
    monkeypatch.setattr(
        services.generations,
        "_profiles",
        GenerationProfileRegistry(
            GenerationPipeline(
                version_manifest=current.version_manifest,
                provider=ExplodingDraftProvider(),
                claims=current.claims,
                exporter=current.exporter,
            )
        ),
    )

    response = client.post(
        f"/api/v1/cases/{case_id}/generations",
        json={"expected_version": 1},
        headers=state_headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "GENERATION_FAILED"
    runs = tuple(uow_factory.store.runs.values())
    assert len(runs) == 1
    assert runs[0].status is RunStatus.VALIDATION_FAILED


def test_generation_readiness_and_not_found_errors_are_safe(
    client: TestClient,
    state_headers: dict[str, str],
) -> None:
    created = client.post(
        "/api/v1/cases",
        json={"inputs": {}},
        headers=state_headers,
    )
    case_id = created.json()["case"]["case_id"]

    blocked = client.post(
        f"/api/v1/cases/{case_id}/generations",
        json={"expected_version": 1},
        headers=state_headers,
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "GENERATION_NOT_READY"
    assert blocked.json()["findings"]
    assert all("safe_message" in item for item in blocked.json()["findings"])

    missing_case = client.get(f"/api/v1/cases/{uuid4()}")
    missing_run = client.get(f"/api/v1/generations/{uuid4()}")
    assert missing_case.status_code == 404
    assert missing_case.json()["error"]["code"] == "CASE_NOT_FOUND"
    assert missing_run.status_code == 404
    assert missing_run.json()["error"]["code"] == "GENERATION_RUN_NOT_FOUND"


@pytest.mark.parametrize("invention_type", ["composition", "performance_improvement"])
def test_optional_structure_is_specification_only_and_exports(
    client: TestClient,
    state_headers: dict[str, str],
    invention_type: str,
) -> None:
    inputs = _ready_inputs()
    inputs["invention_type"] = invention_type
    inputs["structure"] = {"smiles": "CCO"}
    created = client.post(
        "/api/v1/cases",
        json={"inputs": inputs},
        headers=state_headers,
    )

    assert created.status_code == 201
    body = created.json()
    assert body["case"]["status"] == "ready"
    assert body["readiness"] == {
        "can_generate": True,
        "findings": [],
    }

    generated = client.post(
        f"/api/v1/cases/{body['case']['case_id']}/generations",
        json={"expected_version": 1},
        headers=state_headers,
    )
    assert generated.status_code == 202
    draft = generated.json()["draft"]
    solution = next(block for block in draft["blocks"] if block["section"] == "solution")
    assert "사용자 제공 대표 구조 SMILES\nCCO" in solution["content"]
    assert all("CCO" not in claim["text"] for claim in draft["claims"])
    services = cast(FastAPI, client.app).state.application_services
    assert isinstance(services, ApplicationServices)
    view = services.generations.get(UUID(generated.json()["run_id"]))
    assert view.draft is not None
    assert _claim_structure_references(view.draft) == ()

    artifact = client.post(
        f"/api/v1/generations/{generated.json()['run_id']}/artifacts/docx",
        json={},
        headers=state_headers,
    )
    assert artifact.status_code == 201
    downloaded = client.get(artifact.json()["download_path"])
    assert downloaded.status_code == 200
    assert downloaded.content.startswith(b"PK")


def test_optional_structure_equal_to_solution_keeps_api_source_roles_separate(
    client: TestClient,
    state_headers: dict[str, str],
) -> None:
    inputs = _ready_inputs()
    inputs["solution"] = "CCO"
    inputs["structure"] = {"smiles": "CCO"}
    created = client.post(
        "/api/v1/cases",
        json={"inputs": inputs},
        headers=state_headers,
    )
    generated = client.post(
        f"/api/v1/cases/{created.json()['case']['case_id']}/generations",
        json={"expected_version": 1},
        headers=state_headers,
    )

    assert generated.status_code == 202
    assert any("CCO" in claim["text"] for claim in generated.json()["draft"]["claims"])
    services = cast(FastAPI, client.app).state.application_services
    assert isinstance(services, ApplicationServices)
    view = services.generations.get(UUID(generated.json()["run_id"]))
    assert view.draft is not None
    assert _claim_structure_references(view.draft) == ()
    structure_limitation = view.draft.claims[0].limitations[0]
    assert structure_limitation.text == "CCO"
    assert isinstance(structure_limitation.support_references[0], InputFieldReference)
    assert structure_limitation.support_references[0].field_path == "/solution"


def test_claim_feature_capacity_blocks_before_pending_run(
    client: TestClient,
    state_headers: dict[str, str],
    uow_factory: Any,
) -> None:
    inputs = _ready_inputs()
    inputs["inventive_features"] = [f"합성 특징 {index}" for index in range(30)]
    created = client.post(
        "/api/v1/cases",
        json={"inputs": inputs},
        headers=state_headers,
    )

    assert created.status_code == 201
    body = created.json()
    assert body["readiness"]["can_generate"] is False
    finding = next(
        item
        for item in body["readiness"]["findings"]
        if item["code"] == "GENERATION_CAPACITY_EXCEEDED"
    )
    assert finding["field_path"] == "/inputs/inventive_features"
    assert finding["severity"] == "high"
    assert finding["dispositions"] == ["generation_blocked"]

    blocked = client.post(
        f"/api/v1/cases/{body['case']['case_id']}/generations",
        json={"expected_version": 1},
        headers=state_headers,
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "GENERATION_NOT_READY"
    assert any(
        item["code"] == "GENERATION_CAPACITY_EXCEEDED"
        and item["field_path"] == "/inputs/inventive_features"
        and item["severity"] == "high"
        for item in blocked.json()["findings"]
    )
    assert tuple(uow_factory.store.runs.values()) == ()


def test_assertion_capacity_blocks_before_pending_run(
    client: TestClient,
    state_headers: dict[str, str],
    uow_factory: Any,
) -> None:
    inputs = _ready_inputs()
    inputs["technical_field"] = "\n".join(
        f"OLED 조성물 기술분야 근거 {index}" for index in range(50)
    )
    created = client.post(
        "/api/v1/cases",
        json={"inputs": inputs},
        headers=state_headers,
    )

    assert created.status_code == 201
    body = created.json()
    assert body["readiness"]["can_generate"] is False
    finding = next(
        item
        for item in body["readiness"]["findings"]
        if item["code"] == "GENERATION_CAPACITY_EXCEEDED"
    )
    assert finding["field_path"] == "/inputs/technical_field"
    assert finding["severity"] == "high"
    assert finding["dispositions"] == ["generation_blocked"]

    blocked = client.post(
        f"/api/v1/cases/{body['case']['case_id']}/generations",
        json={"expected_version": 1},
        headers=state_headers,
    )

    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "GENERATION_NOT_READY"
    assert any(
        item["code"] == "GENERATION_CAPACITY_EXCEEDED"
        and item["field_path"] == "/inputs/technical_field"
        and item["severity"] == "high"
        for item in blocked.json()["findings"]
    )
    assert tuple(uow_factory.store.runs.values()) == ()


def test_max_ready_performance_rows_generate_successfully(
    client: TestClient,
    state_headers: dict[str, str],
) -> None:
    inputs = _ready_inputs()
    inputs["performance_data"] = [
        {
            "metric": "efficiency",
            "value": index + 1,
            "unit": "%",
            "sample_label": f"시료 {index}",
        }
        for index in range(49)
    ]
    created = client.post(
        "/api/v1/cases",
        json={"inputs": inputs},
        headers=state_headers,
    )

    assert created.status_code == 201
    body = created.json()
    assert body["readiness"]["can_generate"] is True

    generated = client.post(
        f"/api/v1/cases/{body['case']['case_id']}/generations",
        json={"expected_version": 1},
        headers=state_headers,
    )

    assert generated.status_code == 202
    assert generated.json()["status"] == "validated"


def test_list_pagination_is_bounded(
    client: TestClient,
    state_headers: dict[str, str],
) -> None:
    for index in range(3):
        response = client.post(
            "/api/v1/cases",
            json={"inputs": {"invention_title": f"합성 사건 {index}"}},
            headers=state_headers,
        )
        assert response.status_code == 201

    page = client.get("/api/v1/cases?offset=1&limit=1")
    assert page.status_code == 200
    assert page.json()["offset"] == 1
    assert page.json()["limit"] == 1
    assert page.json()["total"] == 3
    assert len(page.json()["items"]) == 1

    invalid = client.get("/api/v1/cases?limit=101")
    assert invalid.status_code == 422
    assert invalid.json() == {
        "error": {
            "code": "REQUEST_VALIDATION_FAILED",
            "message": "요청 형식이 올바르지 않습니다.",
        }
    }
