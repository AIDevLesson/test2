"""PatentPilot FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import cast
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from patentpilot.api.v1.cases import router as cases_router
from patentpilot.api.v1.errors import install_error_handlers, safe_error_response
from patentpilot.api.v1.runtime import router as runtime_router
from patentpilot.application.services import build_application_services
from patentpilot.core.config import RuntimeSettings, load_settings
from patentpilot.core.network import install_outbound_guard, outbound_guard_installed
from patentpilot.domain.generation_versions import LEGACY_GENERATION_VERSION_MANIFEST
from patentpilot.ports.documents import ArtifactStore
from patentpilot.ports.persistence import UnitOfWorkFactory

MAX_REQUEST_BODY_BYTES = 16 * 1024 * 1024


class _RequestBodyTooLarge(Exception):
    pass


class RequestBodyLimitMiddleware:
    """Bound state-changing bodies before JSON parsing allocates unbounded memory."""

    def __init__(self, app: ASGIApp, *, max_body_bytes: int) -> None:
        self._app = app
        self._max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in {"POST", "PATCH"}:
            await self._app(scope, receive, send)
            return

        raw_headers = scope["headers"]
        content_lengths = [
            value for name, value in raw_headers if name.lower() == b"content-length"
        ]
        has_transfer_encoding = any(
            name.lower() == b"transfer-encoding" for name, _value in raw_headers
        )
        if has_transfer_encoding or len(content_lengths) != 1:
            response = safe_error_response(
                status_code=411,
                code="CONTENT_LENGTH_REQUIRED",
                message="요청 본문의 길이를 확인할 수 없습니다.",
            )
            await response(scope, receive, send)
            return
        try:
            content_length_text = content_lengths[0].decode("ascii")
            if not content_length_text.isdigit():
                raise ValueError
            content_length = int(content_length_text)
        except (UnicodeDecodeError, ValueError):
            response = safe_error_response(
                status_code=400,
                code="CONTENT_LENGTH_INVALID",
                message="요청 본문의 길이 형식이 올바르지 않습니다.",
            )
            await response(scope, receive, send)
            return
        if content_length > self._max_body_bytes:
            response = safe_error_response(
                status_code=413,
                code="REQUEST_BODY_TOO_LARGE",
                message="요청 본문이 허용 크기를 초과했습니다.",
            )
            await response(scope, receive, send)
            return

        received_bytes = 0

        async def limited_receive() -> Message:
            nonlocal received_bytes
            message = await receive()
            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > self._max_body_bytes:
                    raise _RequestBodyTooLarge
            return message

        try:
            await self._app(scope, limited_receive, send)
        except _RequestBodyTooLarge:
            response = safe_error_response(
                status_code=413,
                code="REQUEST_BODY_TOO_LARGE",
                message="요청 본문이 허용 크기를 초과했습니다.",
            )
            await response(scope, receive, send)


def _runtime_same_origin(request: Request, settings: RuntimeSettings) -> str | None:
    """Derive one canonical HTTP origin from an approved loopback Host header."""

    raw_host = request.headers.get("host")
    if raw_host is None or raw_host != raw_host.strip():
        return None
    try:
        parsed = urlsplit(f"http://{raw_host}")
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        return None
    if (
        hostname not in settings.allowed_hosts
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        return None
    canonical_host = hostname if port is None else f"{hostname}:{port}"
    if raw_host.lower() != canonical_host:
        return None
    return f"http://{canonical_host}"


def _state_change_origin_allowed(request: Request, settings: RuntimeSettings) -> bool:
    origin = request.headers.get("origin")
    if origin is None:
        return False
    if origin in settings.allowed_origins:
        return True
    return origin == _runtime_same_origin(request, settings)


def create_app(
    settings: RuntimeSettings | None = None,
    *,
    uow_factory: UnitOfWorkFactory | None = None,
    artifact_store: ArtifactStore | None = None,
    frontend_dist: Path | None = None,
) -> FastAPI:
    active_settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        access_logger = logging.getLogger("uvicorn.access")
        previous_access_log_disabled = access_logger.disabled
        access_logger.disabled = True
        install_outbound_guard(
            allowed_external_hosts=(
                frozenset({"api.openai.com"})
                if active_settings.external_ai_enabled
                and active_settings.outbound_network_enabled
                else frozenset()
            )
        )
        if not outbound_guard_installed():
            raise RuntimeError("PatentPilot security initialization failed.")
        app.state.settings = active_settings
        active_factory = uow_factory
        owns_factory = False
        if active_factory is None and active_settings.env != "test":
            from patentpilot.adapters.persistence import initialize_persistence

            active_factory = cast(
                UnitOfWorkFactory,
                initialize_persistence(active_settings.database_url),
            )
            owns_factory = True
        if active_factory is not None:
            from patentpilot.adapters.chemistry import RdkitChemistryService
            from patentpilot.adapters.documents import DocxDocumentExporter, LocalArtifactStore
            from patentpilot.adapters.generation import (
                ConservativeClaimService,
                GroundedMockDraftProvider,
                LegacyConservativeClaimService,
                LegacyGroundedMockDraftProvider,
            )
            from patentpilot.adapters.generation.openai_provider import (
                OpenAIAssistedDraftProvider,
            )

            active_artifact_store = artifact_store
            if active_artifact_store is None:
                artifact_root = Path(active_settings.artifact_dir).absolute()
                artifact_root.mkdir(parents=True, exist_ok=True)
                active_artifact_store = LocalArtifactStore(artifact_root)
            chemistry = RdkitChemistryService()
            provider = (
                OpenAIAssistedDraftProvider(active_settings)
                if active_settings.external_ai_enabled
                else GroundedMockDraftProvider()
            )
            app.state.application_services = build_application_services(
                active_factory,
                chemistry,
                provider,
                ConservativeClaimService(),
                DocxDocumentExporter(),
                active_artifact_store,
                legacy_provider=LegacyGroundedMockDraftProvider(),
                legacy_claims=LegacyConservativeClaimService(),
                legacy_exporter=DocxDocumentExporter(
                    version_manifest=LEGACY_GENERATION_VERSION_MANIFEST
                ),
            )
        try:
            yield
        finally:
            if owns_factory and active_factory is not None:
                dispose = getattr(active_factory, "dispose", None)
                if callable(dispose):
                    dispose()
            access_logger.disabled = previous_access_log_disabled

    app = FastAPI(
        title="PatentPilot",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=active_settings.allowed_hosts,
        www_redirect=False,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(
        RequestBodyLimitMiddleware,
        max_body_bytes=MAX_REQUEST_BODY_BYTES,
    )

    @app.middleware("http")
    async def enforce_request_boundary(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        query_items = request.query_params.multi_items()
        allowed_query_keys = (
            {"offset", "limit"}
            if request.method == "GET" and request.url.path == "/api/v1/cases"
            else set()
        )
        query_keys = [key for key, _value in query_items]
        is_known_api_path = (
            request.url.path in {"/api/v1/health", "/api/v1/runtime", "/api/v1/cases"}
            or request.url.path.startswith("/api/v1/cases/")
            or request.url.path.startswith("/api/v1/generations/")
            or request.url.path.startswith("/api/v1/artifacts/")
        )
        if is_known_api_path and (
            set(query_keys) - allowed_query_keys or len(query_keys) != len(set(query_keys))
        ):
            return safe_error_response(
                status_code=422,
                code="REQUEST_QUERY_INVALID",
                message="요청 쿼리 형식이 올바르지 않습니다.",
            )
        if request.method in {"POST", "PATCH"}:
            if not _state_change_origin_allowed(request, active_settings):
                return safe_error_response(
                    status_code=403,
                    code="ORIGIN_NOT_ALLOWED",
                    message="허용되지 않은 요청 출처입니다.",
                )
            content_type = request.headers.get("content-type", "")
            media_type = content_type.partition(";")[0].strip().lower()
            if media_type != "application/json":
                return safe_error_response(
                    status_code=415,
                    code="JSON_CONTENT_TYPE_REQUIRED",
                    message="상태 변경 요청은 JSON 형식이어야 합니다.",
                )
        return await call_next(request)

    @app.middleware("http")
    async def add_security_headers(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        try:
            response = await call_next(request)
        except Exception:
            response = safe_error_response(
                status_code=500,
                code="INTERNAL_ERROR",
                message="내부 오류로 요청을 완료하지 못했습니다.",
            )
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; connect-src 'self'; img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    install_error_handlers(app)
    app.include_router(runtime_router)
    app.include_router(cases_router)
    if active_settings.env == "production":
        static_root = (frontend_dist or Path("frontend/dist")).resolve(strict=False)

        @app.get("/{asset_path:path}", include_in_schema=False)
        def serve_local_spa(asset_path: str) -> Response:
            if (
                asset_path.startswith("api/")
                or "\\" in asset_path
                or any(part in {".", ".."} for part in asset_path.split("/"))
            ):
                raise HTTPException(status_code=404)
            requested = (static_root / asset_path).resolve(strict=False)
            try:
                requested.relative_to(static_root)
            except ValueError:
                raise HTTPException(status_code=404) from None
            if not requested.is_file() and requested.suffix:
                raise HTTPException(status_code=404)
            target = requested if requested.is_file() else static_root / "index.html"
            if not target.is_file():
                raise HTTPException(status_code=404)
            return FileResponse(target)

    return app


def run() -> None:
    settings = load_settings()
    uvicorn.run(
        "patentpilot.main:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        access_log=False,
    )
