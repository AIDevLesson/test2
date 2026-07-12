"""Health and approved runtime-state endpoints."""

from fastapi import APIRouter, Request

from patentpilot.api.v1.schemas import HealthResponse, RuntimeResponse
from patentpilot.core.network import outbound_guard_installed

router = APIRouter(prefix="/api/v1", tags=["runtime"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@router.get("/runtime", response_model=RuntimeResponse)
def runtime(request: Request) -> RuntimeResponse:
    if not outbound_guard_installed():
        raise RuntimeError("PatentPilot outbound guard is not active.")
    settings = request.app.state.settings
    return RuntimeResponse(
        jurisdiction=settings.jurisdiction,
        document_language=settings.output_language,
        ui_language=settings.ui_language,
        ai_provider=settings.ai_provider,
        external_ai_enabled=settings.external_ai_enabled,
        outbound_network_enabled=settings.outbound_network_enabled,
        prior_art_status=settings.prior_art_status,
    )
