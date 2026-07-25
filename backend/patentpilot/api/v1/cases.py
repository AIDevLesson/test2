"""Local case, immutable-snapshot, and pending-generation routes."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status

from patentpilot.api.v1.schemas import (
    ArtifactCreateRequest,
    ArtifactResponse,
    CaseCreateRequest,
    CaseDetailResponse,
    CaseListResponse,
    CaseSnapshotResponse,
    CaseSummaryResponse,
    CaseUpdateRequest,
    ClaimResponse,
    DraftBlockResponse,
    DraftResponse,
    GenerationCreateRequest,
    GenerationReadinessResponse,
    GenerationRunResponse,
    ValidationFindingResponse,
)
from patentpilot.application.errors import PersistenceFailureError
from patentpilot.application.models import CaseDetailView, CaseListPage, GenerationView
from patentpilot.application.services import ApplicationServices
from patentpilot.ports.documents import docx_download_headers
from patentpilot.ports.persistence import CaseRecord

router = APIRouter(prefix="/api/v1", tags=["cases"])


def get_application_services(request: Request) -> ApplicationServices:
    services = getattr(request.app.state, "application_services", None)
    if not isinstance(services, ApplicationServices):
        raise RuntimeError("PatentPilot application services are unavailable.")
    return services


Services = Annotated[ApplicationServices, Depends(get_application_services)]


def _finding_response(finding: object) -> ValidationFindingResponse:
    return ValidationFindingResponse.model_validate(finding, from_attributes=True)


def _summary_response(record: CaseRecord) -> CaseSummaryResponse:
    if (
        record.jurisdiction.value != "KR"
        or record.document_language.value != "ko"
        or record.strategy.value != "registrability_first"
    ):
        raise PersistenceFailureError()
    return CaseSummaryResponse(
        case_id=record.case_id,
        version=record.version,
        status=record.status,
        invention_title=record.title,
        jurisdiction="KR",
        document_language="ko",
        strategy="registrability_first",
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _detail_response(view: CaseDetailView) -> CaseDetailResponse:
    stored = view.stored_case
    snapshot = stored.latest_snapshot
    return CaseDetailResponse(
        case=_summary_response(stored.case),
        latest_snapshot=CaseSnapshotResponse(
            snapshot_id=snapshot.snapshot_id,
            case_version=snapshot.case_version,
            inputs=view.public_inputs,
            created_at=snapshot.created_at,
        ),
        readiness=GenerationReadinessResponse(
            can_generate=view.readiness.can_generate,
            findings=tuple(_finding_response(item) for item in view.readiness.findings),
        ),
    )


def _list_response(page: CaseListPage) -> CaseListResponse:
    return CaseListResponse(
        items=tuple(_summary_response(item) for item in page.items),
        offset=page.offset,
        limit=page.limit,
        total=page.total,
    )


def _run_response(view: GenerationView) -> GenerationRunResponse:
    run = view.run
    if run.provider.value != "mock":
        raise PersistenceFailureError()
    draft = view.draft
    return GenerationRunResponse(
        run_id=run.run_id,
        case_id=run.case_id,
        snapshot_id=run.snapshot_id,
        case_version=run.case_version,
        provider="mock",
        status=run.status,
        created_at=run.created_at,
        updated_at=run.updated_at,
        draft=(
            None
            if draft is None
            else DraftResponse(
                blocks=tuple(
                    DraftBlockResponse(section=block.section, content=block.content)
                    for block in draft.blocks
                ),
                claims=tuple(
                    ClaimResponse(
                        number=claim.number,
                        parent_number=claim.parent_number,
                        text=claim.text,
                    )
                    for claim in draft.claims
                ),
            )
        ),
    )


@router.post(
    "/cases",
    response_model=CaseDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_case(payload: CaseCreateRequest, services: Services) -> CaseDetailResponse:
    return _detail_response(services.cases.create(payload.inputs))


@router.get("/cases", response_model=CaseListResponse)
def list_cases(
    services: Services,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> CaseListResponse:
    return _list_response(services.cases.list(offset=offset, limit=limit))


@router.get("/cases/{case_id}", response_model=CaseDetailResponse)
def get_case(case_id: UUID, services: Services) -> CaseDetailResponse:
    return _detail_response(services.cases.get(case_id))


@router.patch("/cases/{case_id}", response_model=CaseDetailResponse)
def update_case(
    case_id: UUID,
    payload: CaseUpdateRequest,
    services: Services,
) -> CaseDetailResponse:
    return _detail_response(
        services.cases.update(
            case_id=case_id,
            expected_version=payload.expected_version,
            inputs=payload.inputs,
        )
    )


@router.post(
    "/cases/{case_id}/generations",
    response_model=GenerationRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def request_generation(
    case_id: UUID,
    payload: GenerationCreateRequest,
    services: Services,
) -> GenerationRunResponse:
    return _run_response(
        services.generations.request_and_generate(
            case_id=case_id,
            expected_version=payload.expected_version,
        )
    )


@router.get("/generations/{run_id}", response_model=GenerationRunResponse)
def get_generation(run_id: UUID, services: Services) -> GenerationRunResponse:
    return _run_response(services.generations.get(run_id))


@router.post(
    "/generations/{run_id}/artifacts/docx",
    response_model=ArtifactResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_docx_artifact(
    run_id: UUID,
    payload: ArtifactCreateRequest,
    services: Services,
) -> ArtifactResponse:
    del payload
    metadata = services.generations.export_docx(run_id).metadata
    if metadata.sha256 is None:
        raise PersistenceFailureError()
    return ArtifactResponse(
        artifact_id=metadata.artifact_id,
        run_id=metadata.run_id,
        sha256=metadata.sha256,
        download_path=f"/api/v1/artifacts/{metadata.artifact_id}/docx",
    )


@router.get("/artifacts/{artifact_id}/docx")
def download_docx_artifact(artifact_id: UUID, services: Services) -> Response:
    downloaded = services.generations.download(artifact_id)
    return Response(
        content=downloaded.content,
        media_type=downloaded.artifact.media_type,
        headers=docx_download_headers(downloaded.artifact),
    )
