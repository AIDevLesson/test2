from __future__ import annotations

import zipfile
from io import BytesIO
from pathlib import Path
from typing import cast
from uuid import UUID

import pytest
from docx import Document
from fastapi.testclient import TestClient
from patentpilot.adapters.documents import LocalArtifactStore
from patentpilot.adapters.persistence import initialize_persistence
from patentpilot.application.services import ApplicationServices
from patentpilot.core.config import RuntimeSettings
from patentpilot.domain import (
    DRAFT_REVIEW_WARNING,
    PRIOR_ART_NOTICE,
    DraftBundle,
    InputFieldReference,
)
from patentpilot.main import create_app
from patentpilot.ports.persistence import UnitOfWorkFactory

STATE_HEADERS = {"Origin": "http://127.0.0.1:5173"}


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


def _inputs(
    *,
    performance: bool = False,
    smiles: str = "CCO",
    invention_type: str = "new_compound",
) -> dict[str, object]:
    values: dict[str, object] = {
        "invention_title": "합성 OLED 화합물",
        "invention_type": invention_type,
        "technical_field": "합성 OLED 발광 재료 기술",
        "invention_idea": "사용자가 제공한 합성 OLED 발명 아이디어",
        "problem": "사용자가 제공한 OLED 재료 과제",
        "solution": "사용자가 제공한 OLED 화합물 해결수단",
        "inventive_features": ["사용자가 제공한 치환 특징"],
        "structure": {"smiles": smiles},
        "background": "사용자가 제공한 합성 배경기술",
        "synthesis_route": "사용자가 화합물 A를 합성하였다",
        "expected_effects": None,
        "performance_data": [],
    }
    if performance:
        values["performance_data"] = [{"metric": "efficiency", "value": "12.3", "unit": "%"}]
    return values


def _effects(generation: dict[str, object]) -> str:
    draft = cast(dict[str, object], generation["draft"])
    blocks = cast(list[dict[str, object]], draft["blocks"])
    return str(next(block["content"] for block in blocks if block["section"] == "effects"))


def test_synthetic_core_performance_resume_and_blocker_flow(tmp_path: Path) -> None:
    factory = initialize_persistence(
        "sqlite:///./local-data/patentpilot.db",
        project_root=tmp_path,
    )
    artifact_root = tmp_path / "artifacts"
    artifact_root.mkdir()
    app = create_app(
        RuntimeSettings(env="test"),
        uow_factory=cast(UnitOfWorkFactory, factory),
        artifact_store=LocalArtifactStore(artifact_root),
    )
    try:
        with TestClient(app, base_url="http://127.0.0.1") as client:
            created = client.post(
                "/api/v1/cases",
                json={"inputs": _inputs()},
                headers=STATE_HEADERS,
            )
            assert created.status_code == 201
            assert created.json()["readiness"] == {"can_generate": True, "findings": []}
            case_id = created.json()["case"]["case_id"]

            first = client.post(
                f"/api/v1/cases/{case_id}/generations",
                json={"expected_version": 1},
                headers=STATE_HEADERS,
            )
            assert first.status_code == 202
            assert first.json()["status"] == "validated"
            assert "12.3" not in _effects(first.json())
            assert first.json()["draft"]["claims"][0]["text"].endswith("CCO")

            artifact = client.post(
                f"/api/v1/generations/{first.json()['run_id']}/artifacts/docx",
                json={},
                headers=STATE_HEADERS,
            )
            downloaded = client.get(artifact.json()["download_path"])
            assert downloaded.status_code == 200
            document = Document(BytesIO(downloaded.content))
            document_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
            assert DRAFT_REVIEW_WARNING in document_text
            assert PRIOR_ART_NOTICE in document_text
            with zipfile.ZipFile(BytesIO(downloaded.content)) as package:
                assert (
                    len([name for name in package.namelist() if name.startswith("word/media/")])
                    == 1
                )

            updated = client.patch(
                f"/api/v1/cases/{case_id}",
                json={"expected_version": 1, "inputs": _inputs(performance=True)},
                headers=STATE_HEADERS,
            )
            assert updated.status_code == 200
            resumed = client.get(f"/api/v1/cases/{case_id}")
            assert resumed.json() == updated.json()

            second = client.post(
                f"/api/v1/cases/{case_id}/generations",
                json={"expected_version": 2},
                headers=STATE_HEADERS,
            )
            assert second.status_code == 202
            assert "효율 12.3 %" in _effects(second.json())

            before_blocked = set(artifact_root.glob("*.docx"))
            invalid = client.post(
                "/api/v1/cases",
                json={"inputs": _inputs(smiles="C1")},
                headers=STATE_HEADERS,
            )
            assert invalid.status_code == 201
            assert invalid.json()["readiness"]["can_generate"] is False
            blocked = client.post(
                f"/api/v1/cases/{invalid.json()['case']['case_id']}/generations",
                json={"expected_version": 1},
                headers=STATE_HEADERS,
            )
            assert blocked.status_code == 409
            assert blocked.json()["error"]["code"] == "GENERATION_NOT_READY"
            assert set(artifact_root.glob("*.docx")) == before_blocked
    finally:
        factory.dispose()


@pytest.mark.parametrize("invention_type", ["composition", "performance_improvement"])
def test_optional_structure_full_flow_is_specification_only(
    tmp_path: Path,
    invention_type: str,
) -> None:
    factory = initialize_persistence(
        "sqlite:///./local-data/patentpilot.db",
        project_root=tmp_path,
    )
    artifact_root = tmp_path / "artifacts"
    artifact_root.mkdir()
    app = create_app(
        RuntimeSettings(env="test"),
        uow_factory=cast(UnitOfWorkFactory, factory),
        artifact_store=LocalArtifactStore(artifact_root),
    )
    try:
        with TestClient(app, base_url="http://127.0.0.1") as client:
            created = client.post(
                "/api/v1/cases",
                json={"inputs": _inputs(invention_type=invention_type)},
                headers=STATE_HEADERS,
            )
            assert created.status_code == 201
            assert created.json()["readiness"] == {"can_generate": True, "findings": []}

            generated = client.post(
                f"/api/v1/cases/{created.json()['case']['case_id']}/generations",
                json={"expected_version": 1},
                headers=STATE_HEADERS,
            )
            assert generated.status_code == 202
            draft = generated.json()["draft"]
            solution = next(block for block in draft["blocks"] if block["section"] == "solution")
            assert "사용자 제공 대표 구조 SMILES\nCCO" in solution["content"]
            assert all("CCO" not in claim["text"] for claim in draft["claims"])
            services = app.state.application_services
            assert isinstance(services, ApplicationServices)
            view = services.generations.get(UUID(generated.json()["run_id"]))
            assert view.draft is not None
            assert _claim_structure_references(view.draft) == ()

            artifact = client.post(
                f"/api/v1/generations/{generated.json()['run_id']}/artifacts/docx",
                json={},
                headers=STATE_HEADERS,
            )
            assert artifact.status_code == 201
            downloaded = client.get(artifact.json()["download_path"])
            assert downloaded.status_code == 200
            paragraphs = [
                paragraph.text for paragraph in Document(BytesIO(downloaded.content)).paragraphs
            ]
            assert "사용자 제공 대표 구조 SMILES\nCCO" in "\n".join(paragraphs)
            claim_heading = paragraphs.index("청구항 초안용 근거 골격(법률 문장화 전)")
            assert "CCO" not in "\n".join(paragraphs[claim_heading + 1 :])
            with zipfile.ZipFile(BytesIO(downloaded.content)) as package:
                assert (
                    len([name for name in package.namelist() if name.startswith("word/media/")])
                    == 1
                )
    finally:
        factory.dispose()
