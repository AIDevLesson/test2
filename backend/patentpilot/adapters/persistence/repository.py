"""SQLAlchemy repositories and explicit transaction unit of work."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import PurePosixPath
from typing import Self
from uuid import UUID, uuid4

from patentpilot.adapters.persistence.models import (
    CaseRow,
    DocumentArtifactRow,
    GenerationRunRow,
    InputSnapshotRow,
    ValidationFindingRow,
)
from patentpilot.adapters.persistence.serialization import (
    datetime_from_storage,
    datetime_to_storage,
    deserialize_snapshot,
    serialize_snapshot,
)
from patentpilot.domain.enums import (
    CaseStatus,
    Disposition,
    DocumentLanguage,
    Jurisdiction,
    ProviderKind,
    RunStatus,
    Strategy,
)
from patentpilot.domain.findings import ValidationFinding
from patentpilot.domain.generation_versions import (
    CURRENT_GENERATION_VERSION_MANIFEST,
    GenerationVersionManifest,
)
from patentpilot.domain.inputs import InputSnapshot
from patentpilot.domain.rules import can_transition_run
from patentpilot.ports.persistence import (
    ArtifactKind,
    ArtifactMetadataRecord,
    ArtifactStatus,
    CaseRecord,
    GenerationRunRecord,
    PendingRunConflictError,
    PersistenceIntegrityError,
    RecordNotFoundError,
    StoredCase,
    VersionConflictError,
)
from sqlalchemy import Select, func, select, update
from sqlalchemy.engine import CursorResult, Engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

MAX_FINDINGS_PER_WRITE = 1_000


def _uuid(value: str) -> UUID:
    try:
        parsed = UUID(value)
    except (AttributeError, TypeError, ValueError):
        raise PersistenceIntegrityError() from None
    if str(parsed) != value:
        raise PersistenceIntegrityError()
    return parsed


def _case_record(row: CaseRow) -> CaseRecord:
    try:
        status = CaseStatus(row.status)
        jurisdiction = Jurisdiction(row.jurisdiction)
        language = DocumentLanguage(row.document_language)
        strategy = Strategy(row.strategy)
    except ValueError:
        raise PersistenceIntegrityError() from None
    if row.version <= 0:
        raise PersistenceIntegrityError()
    created_at = datetime_from_storage(row.created_at_utc)
    updated_at = datetime_from_storage(row.updated_at_utc)
    if updated_at < created_at:
        raise PersistenceIntegrityError()
    return CaseRecord(
        case_id=_uuid(row.id),
        title=row.title,
        version=row.version,
        status=status,
        jurisdiction=jurisdiction,
        document_language=language,
        strategy=strategy,
        created_at=created_at,
        updated_at=updated_at,
    )


def _snapshot(row: InputSnapshotRow) -> InputSnapshot:
    snapshot = deserialize_snapshot(row.payload_json, row.payload_sha256)
    if (
        str(snapshot.snapshot_id) != row.id
        or str(snapshot.case_id) != row.case_id
        or snapshot.case_version != row.case_version
        or snapshot.schema_version != row.schema_version
        or datetime_to_storage(snapshot.created_at) != row.created_at_utc
    ):
        raise PersistenceIntegrityError()
    return snapshot


def _stored_case(case_row: CaseRow, snapshot_row: InputSnapshotRow) -> StoredCase:
    case = _case_record(case_row)
    snapshot = _snapshot(snapshot_row)
    if (
        snapshot.case_id != case.case_id
        or snapshot.case_version != case.version
        or snapshot.jurisdiction is not case.jurisdiction
        or snapshot.document_language is not case.document_language
        or snapshot.strategy is not case.strategy
        or snapshot.inputs.invention_title.value != case.title
    ):
        raise PersistenceIntegrityError()
    return StoredCase(case=case, latest_snapshot=snapshot)


def _run_record(row: GenerationRunRow) -> GenerationRunRecord:
    try:
        provider = ProviderKind(row.provider)
        status = RunStatus(row.status)
        manifest = GenerationVersionManifest(
            provider=provider,
            provider_version=row.provider_version,
            draft_template_version=row.draft_template_version,
            claim_template_version=row.claim_template_version,
            output_schema_version=row.output_schema_version,
        )
    except (AttributeError, TypeError, ValueError):
        raise PersistenceIntegrityError() from None
    if row.case_version <= 0:
        raise PersistenceIntegrityError()
    created_at = datetime_from_storage(row.created_at_utc)
    updated_at = datetime_from_storage(row.updated_at_utc)
    if updated_at < created_at:
        raise PersistenceIntegrityError()
    return GenerationRunRecord(
        run_id=_uuid(row.id),
        case_id=_uuid(row.case_id),
        snapshot_id=_uuid(row.snapshot_id),
        case_version=row.case_version,
        provider=provider,
        provider_version=manifest.provider_version,
        draft_template_version=manifest.draft_template_version,
        claim_template_version=manifest.claim_template_version,
        output_schema_version=manifest.output_schema_version,
        status=status,
        created_at=created_at,
        updated_at=updated_at,
    )


def _artifact_record(row: DocumentArtifactRow) -> ArtifactMetadataRecord:
    try:
        kind = ArtifactKind(row.kind)
        status = ArtifactStatus(row.status)
    except ValueError:
        raise PersistenceIntegrityError() from None
    record = ArtifactMetadataRecord(
        artifact_id=_uuid(row.id),
        run_id=_uuid(row.run_id),
        case_id=_uuid(row.case_id),
        snapshot_id=_uuid(row.snapshot_id),
        case_version=row.case_version,
        kind=kind,
        status=status,
        relative_path=row.relative_path,
        sha256=row.sha256,
        error_code=row.error_code,
        created_at=datetime_from_storage(row.created_at_utc),
        updated_at=datetime_from_storage(row.updated_at_utc),
    )
    SqlAlchemyGenerationRunRepository._validate_artifact(record)
    return record


def _latest_snapshot_query(case_id: UUID, version: int) -> Select[tuple[InputSnapshotRow]]:
    return select(InputSnapshotRow).where(
        InputSnapshotRow.case_id == str(case_id),
        InputSnapshotRow.case_version == version,
    )


class SqlAlchemyCaseRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        snapshot: InputSnapshot,
        *,
        status: CaseStatus,
        now: datetime,
    ) -> StoredCase:
        timestamp = datetime_to_storage(now)
        if snapshot.case_version != 1 or datetime_to_storage(snapshot.created_at) != timestamp:
            raise PersistenceIntegrityError()
        payload_json, digest = serialize_snapshot(snapshot)
        case_row = CaseRow(
            id=str(snapshot.case_id),
            title=snapshot.inputs.invention_title.value,
            version=1,
            status=status.value,
            jurisdiction=snapshot.jurisdiction.value,
            document_language=snapshot.document_language.value,
            strategy=snapshot.strategy.value,
            created_at_utc=timestamp,
            updated_at_utc=timestamp,
        )
        snapshot_row = InputSnapshotRow(
            id=str(snapshot.snapshot_id),
            case_id=str(snapshot.case_id),
            case_version=1,
            schema_version=snapshot.schema_version,
            payload_json=payload_json,
            payload_sha256=digest,
            created_at_utc=timestamp,
        )
        try:
            self._session.add(case_row)
            self._session.flush()
            self._session.add(snapshot_row)
            self._session.flush()
        except IntegrityError:
            raise PersistenceIntegrityError() from None
        return _stored_case(case_row, snapshot_row)

    def list(self, *, offset: int = 0, limit: int = 100) -> tuple[CaseRecord, ...]:
        if offset < 0 or limit < 1 or limit > 100:
            raise PersistenceIntegrityError()
        rows = self._session.scalars(
            select(CaseRow)
            .order_by(CaseRow.updated_at_utc.desc(), CaseRow.id.asc())
            .offset(offset)
            .limit(limit)
        ).all()
        return tuple(_case_record(row) for row in rows)

    def count(self) -> int:
        count = self._session.scalar(select(func.count()).select_from(CaseRow))
        if not isinstance(count, int) or count < 0:
            raise PersistenceIntegrityError()
        return count

    def get(self, case_id: UUID) -> StoredCase | None:
        case_row = self._session.get(CaseRow, str(case_id))
        if case_row is None:
            return None
        snapshot_row = self._session.scalar(_latest_snapshot_query(case_id, case_row.version))
        if snapshot_row is None:
            raise PersistenceIntegrityError()
        return _stored_case(case_row, snapshot_row)

    def get_snapshot(self, snapshot_id: UUID) -> InputSnapshot | None:
        row = self._session.get(InputSnapshotRow, str(snapshot_id))
        return None if row is None else _snapshot(row)

    def update(
        self,
        snapshot: InputSnapshot,
        *,
        expected_version: int,
        status: CaseStatus,
        now: datetime,
    ) -> StoredCase:
        timestamp = datetime_to_storage(now)
        if (
            expected_version <= 0
            or snapshot.case_version != expected_version + 1
            or datetime_to_storage(snapshot.created_at) != timestamp
        ):
            raise PersistenceIntegrityError()

        result = self._session.execute(
            update(CaseRow)
            .where(CaseRow.id == str(snapshot.case_id), CaseRow.version == expected_version)
            .values(
                title=snapshot.inputs.invention_title.value,
                version=snapshot.case_version,
                status=status.value,
                jurisdiction=snapshot.jurisdiction.value,
                document_language=snapshot.document_language.value,
                strategy=snapshot.strategy.value,
                updated_at_utc=timestamp,
            )
            .execution_options(synchronize_session=False)
        )
        if not isinstance(result, CursorResult):
            raise PersistenceIntegrityError()
        if result.rowcount != 1:
            if self._session.get(CaseRow, str(snapshot.case_id)) is None:
                raise RecordNotFoundError()
            raise VersionConflictError()

        payload_json, digest = serialize_snapshot(snapshot)
        snapshot_row = InputSnapshotRow(
            id=str(snapshot.snapshot_id),
            case_id=str(snapshot.case_id),
            case_version=snapshot.case_version,
            schema_version=snapshot.schema_version,
            payload_json=payload_json,
            payload_sha256=digest,
            created_at_utc=timestamp,
        )
        try:
            self._session.add(snapshot_row)
            self._session.flush()
        except IntegrityError:
            raise PersistenceIntegrityError() from None
        case_row = self._session.get(CaseRow, str(snapshot.case_id))
        if case_row is None:
            raise PersistenceIntegrityError()
        return _stored_case(case_row, snapshot_row)


class SqlAlchemyGenerationRunRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create_pending(
        self,
        record: GenerationRunRecord,
        *,
        expected_case_version: int,
    ) -> GenerationRunRecord:
        try:
            version_manifest = record.version_manifest
        except (TypeError, ValueError):
            raise PersistenceIntegrityError() from None
        if (
            expected_case_version <= 0
            or record.case_version != expected_case_version
            or record.provider is not ProviderKind.MOCK
            or version_manifest != CURRENT_GENERATION_VERSION_MANIFEST
            or record.status is not RunStatus.PENDING
            or datetime_to_storage(record.created_at) != datetime_to_storage(record.updated_at)
        ):
            raise PersistenceIntegrityError()

        cas_result = self._session.execute(
            update(CaseRow)
            .where(
                CaseRow.id == str(record.case_id),
                CaseRow.version == expected_case_version,
            )
            .values(updated_at_utc=CaseRow.updated_at_utc)
            .execution_options(synchronize_session=False)
        )
        if not isinstance(cas_result, CursorResult):
            raise PersistenceIntegrityError()
        if cas_result.rowcount != 1:
            if self._session.get(CaseRow, str(record.case_id)) is None:
                raise RecordNotFoundError()
            raise VersionConflictError()

        snapshot_exists = self._session.scalar(
            select(InputSnapshotRow.id).where(
                InputSnapshotRow.id == str(record.snapshot_id),
                InputSnapshotRow.case_id == str(record.case_id),
                InputSnapshotRow.case_version == record.case_version,
            )
        )
        if snapshot_exists is None:
            raise PersistenceIntegrityError()

        existing = self._pending_for_snapshot(record.snapshot_id, record.provider)
        if existing is not None:
            raise PendingRunConflictError(_uuid(existing.id))

        timestamp = datetime_to_storage(record.created_at)
        row = GenerationRunRow(
            id=str(record.run_id),
            case_id=str(record.case_id),
            snapshot_id=str(record.snapshot_id),
            case_version=record.case_version,
            provider=record.provider.value,
            provider_version=record.provider_version,
            draft_template_version=record.draft_template_version,
            claim_template_version=record.claim_template_version,
            output_schema_version=record.output_schema_version,
            status=record.status.value,
            created_at_utc=timestamp,
            updated_at_utc=timestamp,
        )
        try:
            with self._session.begin_nested():
                self._session.add(row)
                self._session.flush()
        except IntegrityError:
            existing = self._pending_for_snapshot(record.snapshot_id, record.provider)
            if existing is not None:
                raise PendingRunConflictError(_uuid(existing.id)) from None
            raise PersistenceIntegrityError() from None
        return _run_record(row)

    def _pending_for_snapshot(
        self, snapshot_id: UUID, provider: ProviderKind
    ) -> GenerationRunRow | None:
        return self._session.scalar(
            select(GenerationRunRow).where(
                GenerationRunRow.snapshot_id == str(snapshot_id),
                GenerationRunRow.provider == provider.value,
                GenerationRunRow.status == RunStatus.PENDING.value,
            )
        )

    def get(self, run_id: UUID) -> GenerationRunRecord | None:
        row = self._session.get(GenerationRunRow, str(run_id))
        return None if row is None else _run_record(row)

    def update_status(
        self,
        run_id: UUID,
        *,
        expected_status: RunStatus,
        target_status: RunStatus,
        now: datetime,
    ) -> GenerationRunRecord:
        if not can_transition_run(expected_status, target_status):
            raise PersistenceIntegrityError()
        timestamp = datetime_to_storage(now)
        result = self._session.execute(
            update(GenerationRunRow)
            .where(
                GenerationRunRow.id == str(run_id),
                GenerationRunRow.status == expected_status.value,
            )
            .values(status=target_status.value, updated_at_utc=timestamp)
            .execution_options(synchronize_session=False)
        )
        if not isinstance(result, CursorResult):
            raise PersistenceIntegrityError()
        if result.rowcount != 1:
            if self._session.get(GenerationRunRow, str(run_id)) is None:
                raise RecordNotFoundError()
            raise PersistenceIntegrityError()
        row = self._session.get(GenerationRunRow, str(run_id))
        if row is None:
            raise PersistenceIntegrityError()
        self._session.refresh(row)
        return _run_record(row)

    def add_findings(
        self,
        run_id: UUID,
        findings: tuple[ValidationFinding, ...],
        *,
        now: datetime,
    ) -> None:
        if len(findings) > MAX_FINDINGS_PER_WRITE:
            raise PersistenceIntegrityError()
        run = self._session.get(GenerationRunRow, str(run_id))
        if run is None:
            raise RecordNotFoundError()
        timestamp = datetime_to_storage(now)
        current_count = self._session.scalar(
            select(ValidationFindingRow).where(ValidationFindingRow.run_id == str(run_id))
        )
        if current_count is not None:
            raise PersistenceIntegrityError()
        rows: list[ValidationFindingRow] = []
        for ordinal, finding in enumerate(findings):
            if str(finding.case_id) != run.case_id or str(finding.snapshot_id) != run.snapshot_id:
                raise PersistenceIntegrityError()
            rows.append(
                ValidationFindingRow(
                    id=str(uuid4()),
                    run_id=run.id,
                    case_id=run.case_id,
                    snapshot_id=run.snapshot_id,
                    case_version=run.case_version,
                    ordinal=ordinal,
                    rule_id=finding.rule_id,
                    severity=finding.severity.value,
                    field_path=finding.field_path,
                    code=finding.code,
                    safe_message=finding.safe_message,
                    generation_blocked=(Disposition.GENERATION_BLOCKED in finding.dispositions),
                    user_confirmation_required=(
                        Disposition.USER_CONFIRMATION_REQUIRED in finding.dispositions
                    ),
                    created_at_utc=timestamp,
                )
            )
        try:
            self._session.add_all(rows)
            self._session.flush()
        except IntegrityError:
            raise PersistenceIntegrityError() from None

    def add_artifact(self, record: ArtifactMetadataRecord) -> ArtifactMetadataRecord:
        self._validate_artifact(record)
        run = self._session.get(GenerationRunRow, str(record.run_id))
        if (
            run is None
            or run.case_id != str(record.case_id)
            or run.snapshot_id != str(record.snapshot_id)
            or run.case_version != record.case_version
        ):
            raise PersistenceIntegrityError()
        row = DocumentArtifactRow(
            id=str(record.artifact_id),
            run_id=str(record.run_id),
            case_id=str(record.case_id),
            snapshot_id=str(record.snapshot_id),
            case_version=record.case_version,
            kind=record.kind.value,
            status=record.status.value,
            relative_path=record.relative_path,
            sha256=record.sha256,
            error_code=record.error_code,
            created_at_utc=datetime_to_storage(record.created_at),
            updated_at_utc=datetime_to_storage(record.updated_at),
        )
        try:
            self._session.add(row)
            self._session.flush()
        except IntegrityError:
            raise PersistenceIntegrityError() from None
        return record

    def get_artifact(self, artifact_id: UUID) -> ArtifactMetadataRecord | None:
        row = self._session.get(DocumentArtifactRow, str(artifact_id))
        return None if row is None else _artifact_record(row)

    def get_artifact_for_run(self, run_id: UUID) -> ArtifactMetadataRecord | None:
        row = self._session.scalar(
            select(DocumentArtifactRow)
            .where(DocumentArtifactRow.run_id == str(run_id))
            .order_by(DocumentArtifactRow.created_at_utc.desc(), DocumentArtifactRow.id.asc())
            .limit(1)
        )
        return None if row is None else _artifact_record(row)

    @staticmethod
    def _validate_artifact(record: ArtifactMetadataRecord) -> None:
        if record.kind is not ArtifactKind.DOCX or record.case_version <= 0:
            raise PersistenceIntegrityError()
        datetime_to_storage(record.created_at)
        datetime_to_storage(record.updated_at)
        if record.updated_at < record.created_at:
            raise PersistenceIntegrityError()
        if record.relative_path is not None:
            if (
                "\\" in record.relative_path
                or ":" in record.relative_path
                or "\x00" in record.relative_path
            ):
                raise PersistenceIntegrityError()
            path = PurePosixPath(record.relative_path)
            if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
                raise PersistenceIntegrityError()
        has_valid_digest = (
            record.sha256 is not None
            and len(record.sha256) == 64
            and all(character in "0123456789abcdef" for character in record.sha256)
        )
        valid_shape = (
            (
                record.status is ArtifactStatus.PENDING
                and record.relative_path is None
                and record.sha256 is None
                and record.error_code is None
            )
            or (
                record.status is ArtifactStatus.FAILED
                and record.relative_path is None
                and record.sha256 is None
                and record.error_code is not None
            )
            or (
                record.status is ArtifactStatus.COMPLETED
                and record.relative_path is not None
                and has_valid_digest
                and record.error_code is None
            )
        )
        if not valid_shape:
            raise PersistenceIntegrityError()


class SqlAlchemyUnitOfWork:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session = session_factory()
        self._entered = False
        self._closed = False
        self.cases = SqlAlchemyCaseRepository(self._session)
        self.runs = SqlAlchemyGenerationRunRepository(self._session)

    def __enter__(self) -> Self:
        if self._entered or self._closed:
            raise PersistenceIntegrityError()
        self._entered = True
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: object | None,
    ) -> None:
        del exc_type, traceback
        translate_database_error = isinstance(exc_value, SQLAlchemyError)
        try:
            self._session.rollback()
        finally:
            self._session.close()
            self._closed = True
        if translate_database_error:
            raise PersistenceIntegrityError() from None

    def _require_active(self) -> None:
        if not self._entered or self._closed:
            raise PersistenceIntegrityError()

    def commit(self) -> None:
        self._require_active()
        try:
            self._session.commit()
        except SQLAlchemyError:
            self._session.rollback()
            raise PersistenceIntegrityError() from None

    def rollback(self) -> None:
        self._require_active()
        self._session.rollback()


class SqlAlchemyUnitOfWorkFactory:
    def __init__(self, session_factory: sessionmaker[Session], engine: Engine) -> None:
        self._session_factory = session_factory
        self._engine = engine
        self._disposed = False

    def __call__(self) -> SqlAlchemyUnitOfWork:
        if self._disposed:
            raise PersistenceIntegrityError()
        return SqlAlchemyUnitOfWork(self._session_factory)

    def dispose(self) -> None:
        if not self._disposed:
            self._engine.dispose()
            self._disposed = True

    @property
    def engine(self) -> Engine:
        if self._disposed:
            raise PersistenceIntegrityError()
        return self._engine


UnitOfWorkFactoryBuilder = Callable[[], SqlAlchemyUnitOfWork]
