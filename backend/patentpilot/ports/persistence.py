"""Persistence contracts that do not expose SQLAlchemy or HTTP types."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol, Self
from uuid import UUID

from patentpilot.domain.enums import (
    CaseStatus,
    DocumentLanguage,
    Jurisdiction,
    ProviderKind,
    RunStatus,
    Strategy,
)
from patentpilot.domain.findings import ValidationFinding
from patentpilot.domain.generation_versions import GenerationVersionManifest
from patentpilot.domain.inputs import InputSnapshot


class PersistenceError(RuntimeError):
    """Base exception with a static, non-sensitive message."""


class RecordNotFoundError(PersistenceError):
    def __init__(self) -> None:
        super().__init__("The requested persistence record was not found.")


class VersionConflictError(PersistenceError):
    def __init__(self) -> None:
        super().__init__("The stored version no longer matches the expected version.")


class PendingRunConflictError(PersistenceError):
    def __init__(self, existing_run_id: UUID) -> None:
        self.existing_run_id = existing_run_id
        super().__init__("A pending generation run already exists for this snapshot.")


class PersistenceIntegrityError(PersistenceError):
    def __init__(self) -> None:
        super().__init__("Stored persistence data failed an integrity check.")


class ArtifactKind(StrEnum):
    DOCX = "docx"


class ArtifactStatus(StrEnum):
    PENDING = "pending"
    FAILED = "failed"
    COMPLETED = "completed"


@dataclass(frozen=True, slots=True)
class CaseRecord:
    case_id: UUID
    title: str | None
    version: int
    status: CaseStatus
    jurisdiction: Jurisdiction
    document_language: DocumentLanguage
    strategy: Strategy
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class StoredCase:
    case: CaseRecord
    latest_snapshot: InputSnapshot


@dataclass(frozen=True, slots=True)
class GenerationRunRecord:
    run_id: UUID
    case_id: UUID
    snapshot_id: UUID
    case_version: int
    provider: ProviderKind
    provider_version: str
    draft_template_version: str
    claim_template_version: str
    output_schema_version: str
    status: RunStatus
    created_at: datetime
    updated_at: datetime

    @property
    def version_manifest(self) -> GenerationVersionManifest:
        return GenerationVersionManifest(
            provider=self.provider,
            provider_version=self.provider_version,
            draft_template_version=self.draft_template_version,
            claim_template_version=self.claim_template_version,
            output_schema_version=self.output_schema_version,
        )


@dataclass(frozen=True, slots=True)
class ArtifactMetadataRecord:
    artifact_id: UUID
    run_id: UUID
    case_id: UUID
    snapshot_id: UUID
    case_version: int
    kind: ArtifactKind
    status: ArtifactStatus
    relative_path: str | None
    sha256: str | None
    error_code: str | None
    created_at: datetime
    updated_at: datetime


class CaseRepository(Protocol):
    def create(
        self,
        snapshot: InputSnapshot,
        *,
        status: CaseStatus,
        now: datetime,
    ) -> StoredCase: ...

    def list(self, *, offset: int = 0, limit: int = 100) -> tuple[CaseRecord, ...]: ...

    def count(self) -> int: ...

    def get(self, case_id: UUID) -> StoredCase | None: ...

    def get_snapshot(self, snapshot_id: UUID) -> InputSnapshot | None: ...

    def update(
        self,
        snapshot: InputSnapshot,
        *,
        expected_version: int,
        status: CaseStatus,
        now: datetime,
    ) -> StoredCase: ...


class GenerationRunRepository(Protocol):
    def create_pending(
        self,
        record: GenerationRunRecord,
        *,
        expected_case_version: int,
    ) -> GenerationRunRecord: ...

    def get(self, run_id: UUID) -> GenerationRunRecord | None: ...

    def update_status(
        self,
        run_id: UUID,
        *,
        expected_status: RunStatus,
        target_status: RunStatus,
        now: datetime,
    ) -> GenerationRunRecord: ...

    def add_findings(
        self,
        run_id: UUID,
        findings: tuple[ValidationFinding, ...],
        *,
        now: datetime,
    ) -> None: ...

    def add_artifact(self, record: ArtifactMetadataRecord) -> ArtifactMetadataRecord: ...

    def get_artifact(self, artifact_id: UUID) -> ArtifactMetadataRecord | None: ...

    def get_artifact_for_run(self, run_id: UUID) -> ArtifactMetadataRecord | None: ...


class PersistenceUnitOfWork(Protocol):
    cases: CaseRepository
    runs: GenerationRunRepository

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: object | None,
    ) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> PersistenceUnitOfWork: ...
