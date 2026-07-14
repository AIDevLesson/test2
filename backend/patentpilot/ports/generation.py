"""Provider-neutral draft generation boundary."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from patentpilot.domain import DraftBundle, InputSnapshot, ValidStructureAssessment
from patentpilot.domain.generation_versions import GenerationVersionManifest
from patentpilot.domain.rules import StructureAssessmentResolver


class DraftGenerationError(RuntimeError):
    """Static, non-sensitive provider failure."""


class DraftInputNotReadyError(DraftGenerationError):
    def __init__(self) -> None:
        super().__init__("The immutable input snapshot is not ready for draft generation.")


class UnsafeDraftError(DraftGenerationError):
    def __init__(self, finding_codes: tuple[str, ...] = ()) -> None:
        self.finding_codes = finding_codes
        super().__init__("The generated draft failed grounded-output validation.")


class DraftProvider(Protocol):
    version_manifest: GenerationVersionManifest

    def generate(self, snapshot: InputSnapshot, *, run_id: UUID) -> DraftBundle: ...


class ClaimService(Protocol):
    version_manifest: GenerationVersionManifest

    def populate(
        self,
        snapshot: InputSnapshot,
        bundle: DraftBundle,
        *,
        structure_assessment: ValidStructureAssessment | None = None,
        structure_assessment_resolver: StructureAssessmentResolver | None = None,
    ) -> DraftBundle: ...
