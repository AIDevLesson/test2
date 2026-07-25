"""Document export and local artifact storage boundaries."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import UUID

from patentpilot.domain import DraftBundle, InputSnapshot, RenderedPng
from patentpilot.domain.generation_versions import GenerationVersionManifest


class DocumentExportError(RuntimeError):
    def __init__(self) -> None:
        super().__init__("The DOCX artifact could not be created safely.")


class ArtifactStorageError(RuntimeError):
    def __init__(self) -> None:
        super().__init__("The local artifact could not be finalized safely.")


@dataclass(frozen=True, slots=True)
class DocumentArtifact:
    artifact_id: UUID
    relative_path: str
    absolute_path: Path
    sha256: str
    size_bytes: int
    media_type: str = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def docx_download_headers(artifact: DocumentArtifact) -> dict[str, str]:
    """Build injection-safe headers for a server-generated UUID artifact."""
    expected_name = f"{artifact.artifact_id}.docx"
    if (
        artifact.relative_path != expected_name
        or artifact.absolute_path.name != expected_name
        or artifact.size_bytes <= 0
        or artifact.media_type
        != "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ):
        raise ArtifactStorageError()
    return {
        "Content-Disposition": f'attachment; filename="{expected_name}"',
        "Content-Length": str(artifact.size_bytes),
        "Content-Type": artifact.media_type,
        "X-Content-Type-Options": "nosniff",
    }


class DocumentExporter(Protocol):
    version_manifest: GenerationVersionManifest

    def export(
        self,
        snapshot: InputSnapshot,
        bundle: DraftBundle,
        *,
        depiction: RenderedPng | None = None,
    ) -> bytes: ...


class ArtifactStore(Protocol):
    def write_docx(self, content: bytes, *, artifact_id: UUID) -> DocumentArtifact: ...

    def read_docx(self, *, artifact_id: UUID, expected_sha256: str) -> bytes: ...
