"""Immutable application views shared with the HTTP adapter."""

from __future__ import annotations

from dataclasses import dataclass

from patentpilot.domain import GenerationReadiness, UserInventionInput
from patentpilot.ports.persistence import CaseRecord, GenerationRunRecord, StoredCase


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
