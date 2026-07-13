from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import cast

import pytest
from fastapi.testclient import TestClient
from patentpilot.adapters.documents import LocalArtifactStore
from patentpilot.core.config import RuntimeSettings
from patentpilot.main import (
    MAX_REQUEST_BODY_BYTES,
    RequestBodyLimitMiddleware,
    create_app,
    run,
)
from patentpilot.ports.persistence import PersistenceUnitOfWork, UnitOfWorkFactory
from starlette.types import Message, Receive, Scope, Send


@pytest.mark.parametrize("origin", [None, "null", "https://example.invalid"])
def test_state_changes_require_an_allowlisted_origin(origin: str | None) -> None:
    app = create_app(RuntimeSettings(env="test"), uow_factory=_ExplodingFactory())
    headers = {} if origin is None else {"Origin": origin}

    with TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
        response = client.post("/api/v1/cases", json={"inputs": {}}, headers=headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ORIGIN_NOT_ALLOWED"


@pytest.mark.parametrize(
    ("base_url", "origin"),
    [
        ("http://127.0.0.1:8000", "http://127.0.0.1:8000"),
        ("http://localhost:8000", "http://localhost:8000"),
    ],
)
def test_state_changes_allow_exact_production_same_origin(
    base_url: str,
    origin: str,
    uow_factory: UnitOfWorkFactory,
) -> None:
    app = create_app(
        RuntimeSettings(env="production", port=8000),
        uow_factory=uow_factory,
    )
    with TestClient(app, base_url=base_url) as client:
        response = client.post(
            "/api/v1/cases",
            json={"inputs": {}},
            headers={"Origin": origin},
        )

    assert response.status_code == 201


def test_runtime_same_origin_rejects_mismatched_port(
    uow_factory: UnitOfWorkFactory,
) -> None:
    app = create_app(
        RuntimeSettings(env="production", port=8000),
        uow_factory=uow_factory,
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        response = client.post(
            "/api/v1/cases",
            json={"inputs": {}},
            headers={"Origin": "http://127.0.0.1:8001"},
        )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ORIGIN_NOT_ALLOWED"


@pytest.mark.parametrize(
    "content_type",
    ["", "text/plain", "multipart/form-data", "application/json-patch+json"],
)
def test_state_changes_require_exact_json_media_type(content_type: str) -> None:
    app = create_app(RuntimeSettings(env="test"), uow_factory=_ExplodingFactory())
    headers = {"Origin": "http://127.0.0.1:5173"}
    if content_type:
        headers["Content-Type"] = content_type

    with TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
        response = client.post("/api/v1/cases", content="{}", headers=headers)

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "JSON_CONTENT_TYPE_REQUIRED"


def test_sanitized_422_does_not_reflect_confidential_input(
    client: TestClient,
    state_headers: dict[str, str],
) -> None:
    sentinel = "CONFIDENTIAL-SMILES-SENTINEL-C1CC1"
    response = client.post(
        "/api/v1/cases",
        json={"inputs": {}, sentinel: sentinel},
        headers=state_headers,
    )

    assert response.status_code == 422
    assert sentinel not in response.text
    assert "input" not in response.json()["error"]


def test_malformed_json_does_not_reflect_body_or_parser_details(
    client: TestClient,
    state_headers: dict[str, str],
) -> None:
    sentinel = "CONFIDENTIAL-MALFORMED-JSON-SENTINEL"
    headers = {**state_headers, "Content-Type": "application/json"}
    response = client.post(
        "/api/v1/cases",
        content=f'{{"inputs": "{sentinel}"',
        headers=headers,
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "REQUEST_VALIDATION_FAILED"
    assert sentinel not in response.text
    assert "json_invalid" not in response.text


def test_rejected_patch_has_no_side_effect(
    client: TestClient,
    state_headers: dict[str, str],
) -> None:
    created = client.post(
        "/api/v1/cases",
        json={"inputs": {"invention_title": "원본 합성 제목"}},
        headers=state_headers,
    )
    case_id = created.json()["case"]["case_id"]

    rejected = client.patch(
        f"/api/v1/cases/{case_id}",
        json={"expected_version": 1, "inputs": {"invention_title": "변경 합성 제목"}},
        headers={"Origin": "https://example.invalid"},
    )
    after = client.get(f"/api/v1/cases/{case_id}")

    assert rejected.status_code == 403
    assert rejected.headers["cache-control"] == "no-store"
    assert after.json()["case"]["version"] == 1
    assert after.json()["case"]["invention_title"] == "원본 합성 제목"


def test_oversized_body_is_rejected_before_json_validation() -> None:
    app = create_app(RuntimeSettings(env="test"), uow_factory=_ExplodingFactory())
    headers = {
        "Origin": "http://127.0.0.1:5173",
        "Content-Type": "application/json",
        "Content-Length": str(MAX_REQUEST_BODY_BYTES + 1),
    }
    with TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
        response = client.post("/api/v1/cases", content="{}", headers=headers)

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "REQUEST_BODY_TOO_LARGE"
    assert response.headers["cache-control"] == "no-store"


def test_streamed_body_cannot_exceed_its_declared_bounded_length() -> None:
    sent: list[Message] = []
    received = False

    async def receive() -> Message:
        nonlocal received
        if received:
            return {"type": "http.disconnect"}
        received = True
        return {
            "type": "http.request",
            "body": b"x" * (MAX_REQUEST_BODY_BYTES + 1),
            "more_body": False,
        }

    async def send(message: Message) -> None:
        sent.append(message)

    async def consume_body(scope: Scope, active_receive: Receive, active_send: Send) -> None:
        del scope, active_send
        await active_receive()

    middleware = RequestBodyLimitMiddleware(consume_body, max_body_bytes=MAX_REQUEST_BODY_BYTES)
    scope = cast(
        Scope,
        {
            "type": "http",
            "method": "POST",
            "headers": [(b"content-length", b"1")],
        },
    )

    asyncio.run(middleware(scope, receive, send))

    response_start = next(item for item in sent if item["type"] == "http.response.start")
    response_body = b"".join(
        item.get("body", b"") for item in sent if item["type"] == "http.response.body"
    )
    assert response_start["status"] == 413
    assert b"REQUEST_BODY_TOO_LARGE" in response_body


def test_unknown_or_duplicate_query_parameters_are_rejected_without_reflection(
    client: TestClient,
) -> None:
    sentinel = "CONFIDENTIAL-QUERY-SENTINEL"
    unknown = client.get(f"/api/v1/cases?invention_idea={sentinel}")
    duplicate = client.get("/api/v1/cases?limit=1&limit=2")

    assert unknown.status_code == 422
    assert unknown.json()["error"]["code"] == "REQUEST_QUERY_INVALID"
    assert sentinel not in unknown.text
    assert duplicate.status_code == 422
    assert duplicate.json()["error"]["code"] == "REQUEST_QUERY_INVALID"


def test_uvicorn_access_log_is_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_run(target: object, **kwargs: object) -> None:
        captured["target"] = target
        captured.update(kwargs)

    monkeypatch.setattr("patentpilot.main.load_settings", lambda: RuntimeSettings(env="test"))
    monkeypatch.setattr("patentpilot.main.uvicorn.run", fake_run)

    run()

    assert captured["access_log"] is False


def test_lifespan_disables_access_log_for_direct_uvicorn_launchers() -> None:
    logger = logging.getLogger("uvicorn.access")
    previous = logger.disabled
    app = create_app(RuntimeSettings(env="test"), uow_factory=_ExplodingFactory())

    with TestClient(app, base_url="http://127.0.0.1"):
        assert logger.disabled is True

    assert logger.disabled is previous


def test_sanitized_500_does_not_expose_exception_or_local_path(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app(RuntimeSettings(env="test"), uow_factory=_ExplodingFactory())
    with TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
        response = client.get("/api/v1/cases")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "CONFIDENTIAL" not in response.text
    assert "C:\\private\\patentpilot.db" not in response.text
    assert "Traceback" not in response.text
    assert "CONFIDENTIAL" not in caplog.text
    assert "C:\\private\\patentpilot.db" not in caplog.text


def test_route_table_is_exactly_scoped_to_local_mvp() -> None:
    app = create_app(RuntimeSettings(env="test"), uow_factory=_ExplodingFactory())
    actual: set[tuple[str, str]] = set()
    for included_router in app.routes:
        original_router = getattr(included_router, "original_router", None)
        assert original_router is not None
        for route in original_router.routes:
            methods = getattr(route, "methods", None)
            path = getattr(route, "path", None)
            assert isinstance(methods, set)
            assert isinstance(path, str)
            actual.update((method, path) for method in methods)
    assert actual == {
        ("GET", "/api/v1/health"),
        ("GET", "/api/v1/runtime"),
        ("GET", "/api/v1/cases"),
        ("POST", "/api/v1/cases"),
        ("GET", "/api/v1/cases/{case_id}"),
        ("PATCH", "/api/v1/cases/{case_id}"),
        ("POST", "/api/v1/cases/{case_id}/generations"),
        ("GET", "/api/v1/generations/{run_id}"),
        ("POST", "/api/v1/generations/{run_id}/artifacts/docx"),
        ("GET", "/api/v1/artifacts/{artifact_id}/docx"),
    }


def test_production_serves_spa_and_api_from_same_origin_without_traversal(
    tmp_path: Path,
) -> None:
    dist = tmp_path / "dist"
    assets = dist / "assets"
    artifacts = tmp_path / "artifacts"
    assets.mkdir(parents=True)
    artifacts.mkdir()
    (dist / "index.html").write_text("<main>LOCAL SPA</main>", encoding="utf-8")
    (assets / "app.js").write_text("globalThis.localOnly=true", encoding="utf-8")
    app = create_app(
        RuntimeSettings(env="production", port=8000),
        uow_factory=_ExplodingFactory(),
        artifact_store=LocalArtifactStore(artifacts),
        frontend_dist=dist,
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        root = client.get("/")
        fallback = client.get("/cases/local-view")
        asset = client.get("/assets/app.js")
        missing_asset = client.get("/assets/missing.js")
        traversal = client.get("/%2e%2e/private.txt")
        unknown_api = client.get("/api/v1/unknown")

    assert root.text == "<main>LOCAL SPA</main>"
    assert fallback.text == root.text
    assert asset.text == "globalThis.localOnly=true"
    assert missing_asset.status_code == 404
    assert traversal.status_code == 404
    assert unknown_api.status_code == 404
    assert "LOCAL SPA" not in unknown_api.text
    assert root.headers["content-security-policy"].startswith("default-src 'self'")
    assert root.headers["cache-control"] == "no-store"


def test_mass_assignment_and_non_strict_versions_are_rejected(
    client: TestClient,
    state_headers: dict[str, str],
) -> None:
    injected = client.post(
        "/api/v1/cases",
        json={"inputs": {}, "status": "ready", "provider": "mock"},
        headers=state_headers,
    )
    assert injected.status_code == 422

    created = client.post(
        "/api/v1/cases",
        json={"inputs": {}},
        headers=state_headers,
    )
    case_id = created.json()["case"]["case_id"]
    for invalid_version in (True, "1", 0, 2_147_483_648):
        response = client.patch(
            f"/api/v1/cases/{case_id}",
            json={"expected_version": invalid_version, "inputs": {}},
            headers=state_headers,
        )
        assert response.status_code == 422


class _ExplodingFactory:
    def __call__(self) -> PersistenceUnitOfWork:
        raise RuntimeError("CONFIDENTIAL C:\\private\\patentpilot.db SQL SELECT")


cast(UnitOfWorkFactory, _ExplodingFactory())
