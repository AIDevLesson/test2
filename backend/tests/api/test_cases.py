from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient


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
    assert body["draft"]["claims"] == [
        {
            "number": 1,
            "parent_number": None,
            "text": "합성 해결수단",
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
