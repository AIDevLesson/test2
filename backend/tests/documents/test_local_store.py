from __future__ import annotations

import os
from pathlib import Path
from uuid import UUID

import pytest
from patentpilot.adapters.documents import LocalArtifactStore
from patentpilot.ports.documents import (
    ArtifactStorageError,
    DocumentArtifact,
    docx_download_headers,
)

ARTIFACT_ID = UUID("00000000-0000-0000-0000-000000000899")
SYNTHETIC_DOCX = b"PK\x03\x04synthetic-docx"


def test_uuid_docx_is_atomically_finalized_inside_root(tmp_path: Path) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    artifact = LocalArtifactStore(root).write_docx(SYNTHETIC_DOCX, artifact_id=ARTIFACT_ID)
    assert artifact.relative_path == f"{ARTIFACT_ID}.docx"
    assert artifact.absolute_path.parent == root.resolve()
    assert artifact.absolute_path.read_bytes() == SYNTHETIC_DOCX
    assert artifact.size_bytes == len(SYNTHETIC_DOCX)
    assert not list(root.glob("*.tmp"))
    assert (
        LocalArtifactStore(root).read_docx(
            artifact_id=ARTIFACT_ID,
            expected_sha256=artifact.sha256,
        )
        == SYNTHETIC_DOCX
    )
    assert docx_download_headers(artifact) == {
        "Content-Disposition": f'attachment; filename="{ARTIFACT_ID}.docx"',
        "Content-Length": str(len(SYNTHETIC_DOCX)),
        "Content-Type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "X-Content-Type-Options": "nosniff",
    }


def test_download_headers_reject_non_uuid_filename(tmp_path: Path) -> None:
    artifact = DocumentArtifact(
        artifact_id=ARTIFACT_ID,
        relative_path='unsafe.docx"\r\nX-Injection: true',
        absolute_path=tmp_path / "unsafe.docx",
        sha256="0" * 64,
        size_bytes=1,
    )
    with pytest.raises(ArtifactStorageError):
        docx_download_headers(artifact)


def test_read_rejects_wrong_digest_or_missing_artifact(tmp_path: Path) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    store = LocalArtifactStore(root)
    artifact = store.write_docx(SYNTHETIC_DOCX, artifact_id=ARTIFACT_ID)
    with pytest.raises(ArtifactStorageError):
        store.read_docx(artifact_id=ARTIFACT_ID, expected_sha256="0" * 64)
    with pytest.raises(ArtifactStorageError):
        store.read_docx(artifact_id=UUID(int=1), expected_sha256=artifact.sha256)


def test_existing_target_is_not_overwritten(tmp_path: Path) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    store = LocalArtifactStore(root)
    store.write_docx(SYNTHETIC_DOCX, artifact_id=ARTIFACT_ID)
    with pytest.raises(ArtifactStorageError):
        store.write_docx(b"PKdifferent", artifact_id=ARTIFACT_ID)
    assert (root / f"{ARTIFACT_ID}.docx").read_bytes() == SYNTHETIC_DOCX


def test_simulated_junction_root_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    original = Path.is_junction
    monkeypatch.setattr(Path, "is_junction", lambda path: path == root or original(path))
    with pytest.raises(ArtifactStorageError):
        LocalArtifactStore(root)


def test_atomic_link_failure_removes_partial_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    monkeypatch.setattr(os, "link", lambda _source, _target: (_ for _ in ()).throw(OSError()))
    with pytest.raises(ArtifactStorageError):
        LocalArtifactStore(root).write_docx(SYNTHETIC_DOCX, artifact_id=ARTIFACT_ID)
    assert list(root.iterdir()) == []


def test_link_race_does_not_overwrite_or_delete_a_foreign_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    target = root / f"{ARTIFACT_ID}.docx"

    def fail_with_foreign_target(_source: Path, target_path: Path) -> None:
        target_path.write_bytes(b"foreign")
        raise OSError

    monkeypatch.setattr(os, "link", fail_with_foreign_target)
    with pytest.raises(ArtifactStorageError):
        LocalArtifactStore(root).write_docx(SYNTHETIC_DOCX, artifact_id=ARTIFACT_ID)
    assert target.read_bytes() == b"foreign"
    assert not list(root.glob("*.tmp"))


@pytest.mark.parametrize("content", [b"", b"not-a-docx"])
def test_invalid_content_creates_no_artifact(tmp_path: Path, content: bytes) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    with pytest.raises(ArtifactStorageError):
        LocalArtifactStore(root).write_docx(content, artifact_id=ARTIFACT_ID)
    assert list(root.iterdir()) == []
