"""Application-facing chemistry port without RDKit, persistence, or path types."""

from __future__ import annotations

from typing import Protocol

from patentpilot.domain.inputs import InputSnapshot
from patentpilot.domain.structures import (
    DepictionResult,
    StructureAssessmentResult,
    ValidStructureAssessment,
)


class ChemistryService(Protocol):
    """Assess only immutable user SMILES and depict only a validated result."""

    def assess(self, snapshot: InputSnapshot) -> StructureAssessmentResult | None: ...

    def depict_png(
        self,
        snapshot: InputSnapshot,
        structure: ValidStructureAssessment,
    ) -> DepictionResult: ...
