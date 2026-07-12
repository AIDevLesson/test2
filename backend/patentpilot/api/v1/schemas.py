"""Bounded public API schemas for the local-only MVP."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from patentpilot.domain import (
    CaseStatus,
    Disposition,
    FindingSeverity,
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


class GenerationRunResponse(ApiModel):
    run_id: UUID
    case_id: UUID
    snapshot_id: UUID
    case_version: StrictPositiveInt
    provider: Literal["mock"] = "mock"
    status: Literal["pending"] = "pending"
    created_at: AwareDatetime
    updated_at: AwareDatetime


class ApiErrorDetail(ApiModel):
    code: str = Field(min_length=3, max_length=100)
    message: str = Field(min_length=1, max_length=200)


class ApiErrorResponse(ApiModel):
    error: ApiErrorDetail


class GenerationNotReadyErrorResponse(ApiErrorResponse):
    findings: tuple[ValidationFindingResponse, ...] = Field(max_length=20)
