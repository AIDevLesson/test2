"""Application-facing ports for infrastructure adapters."""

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
