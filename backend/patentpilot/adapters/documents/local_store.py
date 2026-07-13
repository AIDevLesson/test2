"""Atomic UUID-only local DOCX artifact finalization."""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path
from uuid import UUID

from patentpilot.ports.documents import ArtifactStorageError, DocumentArtifact

MAX_DOCX_BYTES = 20_000_000


def _is_link_or_reparse(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junction = getattr(path, "is_junction", None)
    if callable(is_junction) and bool(is_junction()):
        return True
    try:
        info = path.lstat()
    except OSError:
        return False
    attributes = getattr(info, "st_file_attributes", 0)
    return bool(getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0) & attributes)


class LocalArtifactStore:
    def __init__(self, root: Path) -> None:
        supplied = root.absolute()
        for candidate in (supplied, *supplied.parents):
            if candidate.exists() and _is_link_or_reparse(candidate):
                raise ArtifactStorageError()
        self._root = supplied.resolve(strict=True)
        if not self._root.is_dir() or _is_link_or_reparse(self._root):
            raise ArtifactStorageError()

    def write_docx(self, content: bytes, *, artifact_id: UUID) -> DocumentArtifact:
        if not content or len(content) > MAX_DOCX_BYTES or not content.startswith(b"PK"):
            raise ArtifactStorageError()
        name = f"{artifact_id}.docx"
        target = self._root / name
        temporary = self._root / f".{artifact_id}.tmp"
        if (
            target.exists()
            or temporary.exists()
            or _is_link_or_reparse(target)
            or _is_link_or_reparse(temporary)
        ):
            raise ArtifactStorageError()
        finalized = False
        try:
            descriptor = os.open(
                temporary,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0),
                0o600,
            )
            try:
                with os.fdopen(descriptor, "wb", closefd=True) as handle:
                    handle.write(content)
                    handle.flush()
                    os.fsync(handle.fileno())
            except Exception:
                try:
                    os.close(descriptor)
                except OSError:
                    pass
                raise
            if _is_link_or_reparse(self._root) or _is_link_or_reparse(temporary):
                raise ArtifactStorageError()
            os.link(temporary, target)
            finalized = True
            temporary.unlink()
            if _is_link_or_reparse(target) or target.parent.resolve(strict=True) != self._root:
                raise ArtifactStorageError()
            stored = target.read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            if stored != content or hashlib.sha256(stored).hexdigest() != digest:
                raise ArtifactStorageError()
            return DocumentArtifact(
                artifact_id=artifact_id,
                relative_path=name,
                absolute_path=target,
                sha256=digest,
                size_bytes=len(content),
            )
        except ArtifactStorageError:
            if temporary.exists() and not _is_link_or_reparse(temporary):
                temporary.unlink()
            if finalized and target.exists() and not _is_link_or_reparse(target):
                target.unlink()
            raise
        except Exception:
            if temporary.exists() and not _is_link_or_reparse(temporary):
                temporary.unlink()
            if finalized and target.exists() and not _is_link_or_reparse(target):
                target.unlink()
            raise ArtifactStorageError() from None

    def read_docx(self, *, artifact_id: UUID, expected_sha256: str) -> bytes:
        if (
            len(expected_sha256) != 64
            or any(character not in "0123456789abcdef" for character in expected_sha256)
            or _is_link_or_reparse(self._root)
        ):
            raise ArtifactStorageError()
        target = self._root / f"{artifact_id}.docx"
        if (
            not target.is_file()
            or _is_link_or_reparse(target)
            or target.parent.resolve(strict=True) != self._root
        ):
            raise ArtifactStorageError()
        try:
            content = target.read_bytes()
        except OSError:
            raise ArtifactStorageError() from None
        if (
            _is_link_or_reparse(target)
            or target.parent.resolve(strict=True) != self._root
            or not content
            or len(content) > MAX_DOCX_BYTES
            or hashlib.sha256(content).hexdigest() != expected_sha256
        ):
            raise ArtifactStorageError()
        return content
