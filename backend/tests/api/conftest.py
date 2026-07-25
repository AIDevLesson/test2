from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from patentpilot.adapters.documents import LocalArtifactStore
from patentpilot.core.config import RuntimeSettings
from patentpilot.domain import CaseStatus, InputSnapshot, RunStatus, ValidationFinding
from patentpilot.main import create_app
from patentpilot.ports.persistence import (
    ArtifactMetadataRecord,
    ArtifactStatus,
    CaseRecord,
    CaseRepository,
    GenerationRunRecord,
    GenerationRunRepository,
    PendingRunConflictError,
    PersistenceIntegrityError,
    PersistenceUnitOfWork,
    RecordNotFoundError,
    StoredCase,
    VersionConflictError,
)

STATE_HEADERS = {"Origin": "http://127.0.0.1:5173"}


@dataclass(slots=True)
class MemoryStore:
    cases: dict[UUID, StoredCase] = field(default_factory=dict)
    runs: dict[UUID, GenerationRunRecord] = field(default_factory=dict)
    snapshot_history: dict[UUID, list[InputSnapshot]] = field(default_factory=dict)
    artifacts: dict[UUID, ArtifactMetadataRecord] = field(default_factory=dict)


class MemoryCaseRepository:
    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    @staticmethod
    def _record(
        snapshot: InputSnapshot,
        *,
        status: CaseStatus,
        created_at: datetime,
        updated_at: datetime,
    ) -> CaseRecord:
        return CaseRecord(
            case_id=snapshot.case_id,
            title=snapshot.inputs.invention_title.value,
            version=snapshot.case_version,
            status=status,
            jurisdiction=snapshot.jurisdiction,
            document_language=snapshot.document_language,
            strategy=snapshot.strategy,
            created_at=created_at,
            updated_at=updated_at,
        )

    def create(
        self,
        snapshot: InputSnapshot,
        *,
        status: CaseStatus,
        now: datetime,
    ) -> StoredCase:
        if snapshot.case_id in self._store.cases:
            raise PersistenceIntegrityError()
        record = self._record(snapshot, status=status, created_at=now, updated_at=now)
        stored = StoredCase(case=record, latest_snapshot=snapshot)
        self._store.cases[snapshot.case_id] = stored
        self._store.snapshot_history[snapshot.case_id] = [snapshot]
        return stored

    def list(self, *, offset: int = 0, limit: int = 100) -> tuple[CaseRecord, ...]:
        records = tuple(
            sorted(
                (stored.case for stored in self._store.cases.values()),
                key=lambda item: (-item.updated_at.timestamp(), str(item.case_id)),
            )
        )
        return records[offset : offset + limit]

    def count(self) -> int:
        return len(self._store.cases)

    def get(self, case_id: UUID) -> StoredCase | None:
        return self._store.cases.get(case_id)

    def get_snapshot(self, snapshot_id: UUID) -> InputSnapshot | None:
        return next(
            (
                snapshot
                for history in self._store.snapshot_history.values()
                for snapshot in history
                if snapshot.snapshot_id == snapshot_id
            ),
            None,
        )

    def update(
        self,
        snapshot: InputSnapshot,
        *,
        expected_version: int,
        status: CaseStatus,
        now: datetime,
    ) -> StoredCase:
        current = self._store.cases.get(snapshot.case_id)
        if current is None:
            raise RecordNotFoundError()
        if current.case.version != expected_version:
            raise VersionConflictError()
        record = self._record(
            snapshot,
            status=status,
            created_at=current.case.created_at,
            updated_at=now,
        )
        stored = StoredCase(case=record, latest_snapshot=snapshot)
        self._store.cases[snapshot.case_id] = stored
        self._store.snapshot_history[snapshot.case_id].append(snapshot)
        return stored


class MemoryGenerationRunRepository:
    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    def create_pending(
        self,
        record: GenerationRunRecord,
        *,
        expected_case_version: int,
    ) -> GenerationRunRecord:
        current = self._store.cases.get(record.case_id)
        if current is None:
            raise RecordNotFoundError()
        if (
            current.case.version != expected_case_version
            or current.latest_snapshot.snapshot_id != record.snapshot_id
        ):
            raise VersionConflictError()
        for existing in self._store.runs.values():
            if existing.snapshot_id == record.snapshot_id and existing.status is RunStatus.PENDING:
                raise PendingRunConflictError(existing.run_id)
        self._store.runs[record.run_id] = record
        return record

    def get(self, run_id: UUID) -> GenerationRunRecord | None:
        return self._store.runs.get(run_id)

    def update_status(
        self,
        run_id: UUID,
        *,
        expected_status: RunStatus,
        target_status: RunStatus,
        now: datetime,
    ) -> GenerationRunRecord:
        current = self._store.runs.get(run_id)
        if current is None:
            raise RecordNotFoundError()
        if current.status is not expected_status:
            raise PersistenceIntegrityError()
        updated = replace(current, status=target_status, updated_at=now)
        self._store.runs[run_id] = updated
        return updated

    def add_findings(
        self,
        run_id: UUID,
        findings: tuple[ValidationFinding, ...],
        *,
        now: datetime,
    ) -> None:
        del run_id, findings, now
        raise NotImplementedError

    def add_artifact(self, record: ArtifactMetadataRecord) -> ArtifactMetadataRecord:
        if record.artifact_id in self._store.artifacts:
            raise PersistenceIntegrityError()
        self._store.artifacts[record.artifact_id] = record
        return record

    def get_artifact(self, artifact_id: UUID) -> ArtifactMetadataRecord | None:
        return self._store.artifacts.get(artifact_id)

    def get_artifact_for_run(self, run_id: UUID) -> ArtifactMetadataRecord | None:
        return next(
            (
                record
                for record in self._store.artifacts.values()
                if record.run_id == run_id and record.status is ArtifactStatus.COMPLETED
            ),
            None,
        )


class MemoryUnitOfWork:
    cases: CaseRepository
    runs: GenerationRunRepository

    def __init__(self, store: MemoryStore) -> None:
        self.cases = MemoryCaseRepository(store)
        self.runs = MemoryGenerationRunRepository(store)

    def __enter__(self) -> MemoryUnitOfWork:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: object | None,
    ) -> None:
        del exc_type, exc_value, traceback

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None


class MemoryUnitOfWorkFactory:
    def __init__(self, store: MemoryStore) -> None:
        self.store = store

    def __call__(self) -> PersistenceUnitOfWork:
        return MemoryUnitOfWork(self.store)


@pytest.fixture
def uow_factory() -> MemoryUnitOfWorkFactory:
    return MemoryUnitOfWorkFactory(MemoryStore())


@pytest.fixture
def client(uow_factory: MemoryUnitOfWorkFactory, tmp_path: Path) -> Iterator[TestClient]:
    artifact_root = tmp_path / "artifacts"
    artifact_root.mkdir()
    app = create_app(
        RuntimeSettings(env="test"),
        uow_factory=uow_factory,
        artifact_store=LocalArtifactStore(artifact_root),
    )
    with TestClient(app, base_url="http://127.0.0.1") as active_client:
        yield active_client


@pytest.fixture
def state_headers() -> dict[str, str]:
    return dict(STATE_HEADERS)
