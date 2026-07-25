"""Immutable application views shared with the HTTP adapter."""

from __future__ import annotations

from dataclasses import dataclass

from patentpilot.domain import DraftBundle, GenerationReadiness, UserInventionInput
from patentpilot.ports.documents import DocumentArtifact
from patentpilot.ports.persistence import (
    ArtifactMetadataRecord,
    CaseRecord,
    GenerationRunRecord,
    StoredCase,
)


@dataclass(frozen=True, slots=True)
class CaseDetailView:
    stored_case: StoredCase
    public_inputs: UserInventionInput
    readiness: GenerationReadiness


@dataclass(frozen=True, slots=True)
class CaseListPage:
    items: tuple[CaseRecord, ...]
    offset: int
    limit: int
    total: int


@dataclass(frozen=True, slots=True)
class PendingGenerationView:
    run: GenerationRunRecord


@dataclass(frozen=True, slots=True)
class GenerationView:
    run: GenerationRunRecord
    draft: DraftBundle | None = None


@dataclass(frozen=True, slots=True)
class ArtifactView:
    metadata: ArtifactMetadataRecord


@dataclass(frozen=True, slots=True)
class DownloadedArtifactView:
    artifact: DocumentArtifact
    content: bytes
