"""Bounded public API schemas for the local-only MVP."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from patentpilot.domain import (
    CaseStatus,
    Disposition,
    DraftSection,
    FindingSeverity,
    RunStatus,
    UserInventionInput,
)

MAX_CASE_VERSION = 2_147_483_647
StrictPositiveInt = Annotated[int, Field(strict=True, gt=0, le=MAX_CASE_VERSION)]
StrictNonNegativeInt = Annotated[int, Field(strict=True, ge=0)]


class ApiModel(BaseModel):
    """Reject server-owned or otherwise unknown public fields."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
        validate_default=True,
    )


class HealthResponse(ApiModel):
    status: Literal["ok"] = "ok"


class RuntimeResponse(ApiModel):
    status: Literal["ready"] = "ready"
    jurisdiction: Literal["KR"] = "KR"
    document_language: Literal["ko"] = "ko"
    ui_language: Literal["ko"] = "ko"
    ai_provider: Literal["mock"] = "mock"
    external_ai_enabled: Literal[False] = False
    outbound_network_enabled: Literal[False] = False
    application_outbound_guard_enabled: Literal[True] = True
    prior_art_status: Literal["not_searched"] = "not_searched"


class CaseCreateRequest(ApiModel):
    inputs: UserInventionInput


class CaseUpdateRequest(ApiModel):
    """Replace the whole current form using optimistic concurrency."""

    expected_version: StrictPositiveInt
    inputs: UserInventionInput


class GenerationCreateRequest(ApiModel):
    expected_version: StrictPositiveInt


class ArtifactCreateRequest(ApiModel):
    pass


class ValidationFindingResponse(ApiModel):
    rule_id: str = Field(min_length=3, max_length=200)
    severity: FindingSeverity
    field_path: str = Field(min_length=1, max_length=200)
    code: str = Field(min_length=3, max_length=200)
    safe_message: str = Field(min_length=1, max_length=500)
    dispositions: tuple[Disposition, ...] = Field(default=(), max_length=2)


class GenerationReadinessResponse(ApiModel):
    can_generate: bool
    findings: tuple[ValidationFindingResponse, ...] = Field(default=(), max_length=20)


class CaseSnapshotResponse(ApiModel):
    snapshot_id: UUID
    case_version: StrictPositiveInt
    inputs: UserInventionInput
    created_at: AwareDatetime


class CaseSummaryResponse(ApiModel):
    case_id: UUID
    version: StrictPositiveInt
    status: CaseStatus
    invention_title: str | None = Field(default=None, max_length=500)
    jurisdiction: Literal["KR"] = "KR"
    document_language: Literal["ko"] = "ko"
    strategy: Literal["registrability_first"] = "registrability_first"
    created_at: AwareDatetime
    updated_at: AwareDatetime


class CaseDetailResponse(ApiModel):
    case: CaseSummaryResponse
    latest_snapshot: CaseSnapshotResponse
    readiness: GenerationReadinessResponse


class CaseListResponse(ApiModel):
    items: tuple[CaseSummaryResponse, ...] = Field(max_length=100)
    offset: StrictNonNegativeInt
    limit: Annotated[int, Field(strict=True, ge=1, le=100)]
    total: StrictNonNegativeInt


class DraftBlockResponse(ApiModel):
    section: DraftSection
    content: str = Field(min_length=1, max_length=10_000)


class ClaimResponse(ApiModel):
    number: Annotated[int, Field(strict=True, ge=1, le=30)]
    parent_number: Annotated[int, Field(strict=True, ge=1, le=29)] | None = None
    text: str = Field(min_length=1, max_length=10_000)


class DraftResponse(ApiModel):
    blocks: tuple[DraftBlockResponse, ...] = Field(min_length=8, max_length=8)
    claims: tuple[ClaimResponse, ...] = Field(min_length=1, max_length=30)
    review_required: Literal[True] = True
    prior_art_status: Literal["not_searched"] = "not_searched"


class GenerationRunResponse(ApiModel):
    run_id: UUID
    case_id: UUID
    snapshot_id: UUID
    case_version: StrictPositiveInt
    provider: Literal["mock"] = "mock"
    status: RunStatus
    created_at: AwareDatetime
    updated_at: AwareDatetime
    draft: DraftResponse | None = None


class ArtifactResponse(ApiModel):
    artifact_id: UUID
    run_id: UUID
    status: Literal["completed"] = "completed"
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    download_path: str = Field(pattern=r"^/api/v1/artifacts/[0-9a-f-]{36}/docx$")


class ApiErrorDetail(ApiModel):
    code: str = Field(min_length=3, max_length=100)
    message: str = Field(min_length=1, max_length=200)


class ApiErrorResponse(ApiModel):
    error: ApiErrorDetail


class GenerationNotReadyErrorResponse(ApiErrorResponse):
    findings: tuple[ValidationFindingResponse, ...] = Field(max_length=20)
