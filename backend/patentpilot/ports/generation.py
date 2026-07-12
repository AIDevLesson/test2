"""Provider-neutral draft generation boundary."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from patentpilot.domain import DraftBundle, InputSnapshot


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
    def generate(self, snapshot: InputSnapshot, *, run_id: UUID) -> DraftBundle: ...
