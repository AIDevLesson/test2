"""Application-facing ports for infrastructure adapters."""

from patentpilot.ports.chemistry import ChemistryService
from patentpilot.ports.persistence import (
    ArtifactKind,
    ArtifactMetadataRecord,
    ArtifactStatus,
    CaseRecord,
    CaseRepository,
    GenerationRunRecord,
    GenerationRunRepository,
    PendingRunConflictError,
    PersistenceError,
    PersistenceIntegrityError,
    PersistenceUnitOfWork,
    RecordNotFoundError,
    StoredCase,
    UnitOfWorkFactory,
    VersionConflictError,
)

__all__ = [
    "ArtifactKind",
    "ArtifactMetadataRecord",
    "ArtifactStatus",
    "CaseRecord",
    "CaseRepository",
    "ChemistryService",
    "GenerationRunRecord",
    "GenerationRunRepository",
    "PendingRunConflictError",
    "PersistenceError",
    "PersistenceIntegrityError",
    "PersistenceUnitOfWork",
    "RecordNotFoundError",
    "StoredCase",
    "UnitOfWorkFactory",
    "VersionConflictError",
]
from patentpilot.ports.generation import (
    DraftGenerationError,
    DraftInputNotReadyError,
    DraftProvider,
    UnsafeDraftError,
)

__all__ = [
    "DraftGenerationError",
    "DraftInputNotReadyError",
    "DraftProvider",
    "UnsafeDraftError",
]
