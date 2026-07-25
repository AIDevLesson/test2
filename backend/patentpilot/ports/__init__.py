"""Application-facing ports for infrastructure adapters."""

from patentpilot.ports.chemistry import ChemistryService
from patentpilot.ports.documents import (
    ArtifactStorageError,
    ArtifactStore,
    DocumentArtifact,
    DocumentExporter,
    DocumentExportError,
    docx_download_headers,
)
from patentpilot.ports.generation import (
    DraftGenerationError,
    DraftInputNotReadyError,
    DraftProvider,
    UnsafeDraftError,
)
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
    "ArtifactStorageError",
    "ArtifactStore",
    "CaseRecord",
    "CaseRepository",
    "ChemistryService",
    "DocumentArtifact",
    "DocumentExportError",
    "DocumentExporter",
    "DraftGenerationError",
    "DraftInputNotReadyError",
    "DraftProvider",
    "GenerationRunRecord",
    "GenerationRunRepository",
    "PendingRunConflictError",
    "PersistenceError",
    "PersistenceIntegrityError",
    "PersistenceUnitOfWork",
    "RecordNotFoundError",
    "StoredCase",
    "UnitOfWorkFactory",
    "UnsafeDraftError",
    "VersionConflictError",
    "docx_download_headers",
]
