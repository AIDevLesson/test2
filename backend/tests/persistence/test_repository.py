from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from patentpilot.adapters.persistence.models import (
    CaseRow,
    DocumentArtifactRow,
    GenerationRunRow,
    InputSnapshotRow,
    ValidationFindingRow,
)
from patentpilot.domain.enums import CaseStatus, ProviderKind, RunStatus
from patentpilot.domain.findings import blocking_finding
from patentpilot.domain.generation_versions import (
    CURRENT_GENERATION_VERSION_MANIFEST,
    LEGACY_GENERATION_VERSION_MANIFEST,
)
from patentpilot.ports.persistence import (
    ArtifactKind,
    ArtifactMetadataRecord,
    ArtifactStatus,
    GenerationRunRecord,
    PendingRunConflictError,
    PersistenceIntegrityError,
    VersionConflictError,
)
from sqlalchemy import func, select, text
from sqlalchemy.exc import DatabaseError

from .conftest import PersistenceHarness, synthetic_snapshot


def _row_count(harness: PersistenceHarness, row_type: type[object]) -> int:
    with harness.engine.connect() as connection:
        value = connection.scalar(select(func.count()).select_from(row_type))
    assert isinstance(value, int)
    return value


def _pending_run(
    snapshot_id: UUID,
    case_id: UUID,
    case_version: int,
    now: datetime,
) -> GenerationRunRecord:
    return GenerationRunRecord(
        run_id=uuid4(),
        case_id=case_id,
        snapshot_id=snapshot_id,
        case_version=case_version,
        provider=ProviderKind.MOCK,
        provider_version=CURRENT_GENERATION_VERSION_MANIFEST.provider_version,
        draft_template_version=CURRENT_GENERATION_VERSION_MANIFEST.draft_template_version,
        claim_template_version=CURRENT_GENERATION_VERSION_MANIFEST.claim_template_version,
        output_schema_version=CURRENT_GENERATION_VERSION_MANIFEST.output_schema_version,
        status=RunStatus.PENDING,
        created_at=now,
        updated_at=now,
    )


def test_it_db_002_explicit_uow_rolls_back_without_commit(
    persistence_harness: PersistenceHarness,
) -> None:
    snapshot = synthetic_snapshot()
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(snapshot, status=CaseStatus.READY, now=snapshot.created_at)

    assert _row_count(persistence_harness, CaseRow) == 0
    assert _row_count(persistence_harness, InputSnapshotRow) == 0


def test_it_db_002_commits_case_run_finding_and_artifact_atomically(
    persistence_harness: PersistenceHarness,
) -> None:
    snapshot = synthetic_snapshot()
    run = _pending_run(
        snapshot.snapshot_id,
        snapshot.case_id,
        snapshot.case_version,
        snapshot.created_at + timedelta(seconds=1),
    )
    finding = blocking_finding(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        rule_id="VAL-SYNTH-001",
        field_path="/solution",
        code="SYNTH_BLOCK",
        message_key="required_input_missing",
    )
    artifact_now = run.created_at + timedelta(seconds=1)
    artifact = ArtifactMetadataRecord(
        artifact_id=uuid4(),
        run_id=run.run_id,
        case_id=run.case_id,
        snapshot_id=run.snapshot_id,
        case_version=run.case_version,
        kind=ArtifactKind.DOCX,
        status=ArtifactStatus.PENDING,
        relative_path=None,
        sha256=None,
        error_code=None,
        created_at=artifact_now,
        updated_at=artifact_now,
    )

    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(snapshot, status=CaseStatus.READY, now=snapshot.created_at)
        unit_of_work.runs.create_pending(run, expected_case_version=1)
        unit_of_work.runs.add_findings(run.run_id, (finding,), now=run.created_at)
        unit_of_work.runs.add_artifact(artifact)
        unit_of_work.commit()

    assert _row_count(persistence_harness, CaseRow) == 1
    assert _row_count(persistence_harness, InputSnapshotRow) == 1
    assert _row_count(persistence_harness, GenerationRunRow) == 1
    assert _row_count(persistence_harness, ValidationFindingRow) == 1
    assert _row_count(persistence_harness, DocumentArtifactRow) == 1
    with persistence_harness.factory() as unit_of_work:
        stored = unit_of_work.cases.get(snapshot.case_id)
        stored_run = unit_of_work.runs.get(run.run_id)
    assert stored is not None
    assert stored.latest_snapshot == snapshot
    assert stored_run == run


def test_it_db_002_failure_rolls_back_entire_relationship_chain(
    persistence_harness: PersistenceHarness,
) -> None:
    snapshot = synthetic_snapshot()
    wrong_snapshot = synthetic_snapshot()
    bad_run = _pending_run(
        wrong_snapshot.snapshot_id,
        snapshot.case_id,
        snapshot.case_version,
        snapshot.created_at + timedelta(seconds=1),
    )

    with pytest.raises(PersistenceIntegrityError):
        with persistence_harness.factory() as unit_of_work:
            unit_of_work.cases.create(snapshot, status=CaseStatus.READY, now=snapshot.created_at)
            unit_of_work.runs.create_pending(bad_run, expected_case_version=1)
            unit_of_work.commit()

    assert _row_count(persistence_harness, CaseRow) == 0
    assert _row_count(persistence_harness, InputSnapshotRow) == 0
    assert _row_count(persistence_harness, GenerationRunRow) == 0


def test_it_db_003_snapshot_update_is_append_only_and_versioned(
    persistence_harness: PersistenceHarness,
) -> None:
    first = synthetic_snapshot(efficiency=Decimal("12.3400"))
    second_time = first.created_at + timedelta(minutes=1)
    second = synthetic_snapshot(
        case_id=first.case_id,
        case_version=2,
        now=second_time,
        title="합성 OLED 발명 개정",
        efficiency=Decimal("13.4500"),
    )
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(first, status=CaseStatus.READY, now=first.created_at)
        unit_of_work.commit()
    with persistence_harness.engine.connect() as connection:
        original_payload = connection.scalar(
            select(InputSnapshotRow.payload_json).where(
                InputSnapshotRow.id == str(first.snapshot_id)
            )
        )

    with persistence_harness.factory() as unit_of_work:
        updated = unit_of_work.cases.update(
            second,
            expected_version=1,
            status=CaseStatus.READY,
            now=second.created_at,
        )
        unit_of_work.commit()

    assert updated.case.version == 2
    assert updated.latest_snapshot == second
    assert _row_count(persistence_harness, InputSnapshotRow) == 2
    with persistence_harness.engine.connect() as connection:
        assert (
            connection.scalar(
                select(InputSnapshotRow.payload_json).where(
                    InputSnapshotRow.id == str(first.snapshot_id)
                )
            )
            == original_payload
        )

    stale = synthetic_snapshot(
        case_id=first.case_id,
        case_version=2,
        now=second_time + timedelta(minutes=1),
        title="충돌하는 합성 갱신",
    )
    with pytest.raises(VersionConflictError):
        with persistence_harness.factory() as unit_of_work:
            unit_of_work.cases.update(
                stale,
                expected_version=1,
                status=CaseStatus.READY,
                now=stale.created_at,
            )
            unit_of_work.commit()

    assert _row_count(persistence_harness, InputSnapshotRow) == 2
    with persistence_harness.factory() as unit_of_work:
        stored = unit_of_work.cases.get(first.case_id)
    assert stored is not None
    assert stored.case.version == 2
    assert stored.latest_snapshot == second


def test_it_db_003_concurrent_updates_allow_exactly_one_version_winner(
    persistence_harness: PersistenceHarness,
) -> None:
    first = synthetic_snapshot(title="합성 동시성 원본")
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(first, status=CaseStatus.READY, now=first.created_at)
        unit_of_work.commit()

    barrier = Barrier(2)

    def update_once(index: int) -> str:
        snapshot = synthetic_snapshot(
            case_id=first.case_id,
            case_version=2,
            now=first.created_at + timedelta(minutes=index + 1),
            title=f"합성 동시성 갱신 {index}",
        )
        barrier.wait()
        try:
            with persistence_harness.factory() as unit_of_work:
                unit_of_work.cases.update(
                    snapshot,
                    expected_version=1,
                    status=CaseStatus.READY,
                    now=snapshot.created_at,
                )
                unit_of_work.commit()
        except VersionConflictError:
            return "conflict"
        return "updated"

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = sorted(executor.map(update_once, (0, 1)))

    assert outcomes == ["conflict", "updated"]
    assert _row_count(persistence_harness, InputSnapshotRow) == 2
    with persistence_harness.factory() as unit_of_work:
        stored = unit_of_work.cases.get(first.case_id)
    assert stored is not None
    assert stored.case.version == 2
    assert stored.latest_snapshot.inputs.invention_title.value in {
        "합성 동시성 갱신 0",
        "합성 동시성 갱신 1",
    }


def test_it_db_003_database_triggers_reject_snapshot_update_and_delete(
    persistence_harness: PersistenceHarness,
) -> None:
    snapshot = synthetic_snapshot()
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(snapshot, status=CaseStatus.READY, now=snapshot.created_at)
        unit_of_work.commit()

    with pytest.raises(DatabaseError, match="immutable_snapshot"):
        with persistence_harness.engine.begin() as connection:
            connection.execute(
                text("UPDATE input_snapshots SET schema_version = 'input-v1' WHERE id = :id"),
                {"id": str(snapshot.snapshot_id)},
            )
    with pytest.raises(DatabaseError, match="immutable_snapshot"):
        with persistence_harness.engine.begin() as connection:
            connection.execute(
                text("DELETE FROM input_snapshots WHERE id = :id"),
                {"id": str(snapshot.snapshot_id)},
            )
    assert _row_count(persistence_harness, InputSnapshotRow) == 1


def test_pending_run_requires_current_case_version_and_is_unique(
    persistence_harness: PersistenceHarness,
) -> None:
    snapshot = synthetic_snapshot()
    now = snapshot.created_at + timedelta(seconds=1)
    first = _pending_run(snapshot.snapshot_id, snapshot.case_id, 1, now)
    duplicate = _pending_run(snapshot.snapshot_id, snapshot.case_id, 1, now)
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(snapshot, status=CaseStatus.READY, now=snapshot.created_at)
        unit_of_work.runs.create_pending(first, expected_case_version=1)
        unit_of_work.commit()

    with pytest.raises(PendingRunConflictError) as caught:
        with persistence_harness.factory() as unit_of_work:
            unit_of_work.runs.create_pending(duplicate, expected_case_version=1)
            unit_of_work.commit()
    assert caught.value.existing_run_id == first.run_id
    assert _row_count(persistence_harness, GenerationRunRow) == 1

    with pytest.raises(VersionConflictError):
        with persistence_harness.factory() as unit_of_work:
            unit_of_work.runs.create_pending(
                _pending_run(snapshot.snapshot_id, snapshot.case_id, 2, now),
                expected_case_version=2,
            )


def test_new_pending_run_persists_exact_current_version_manifest(
    persistence_harness: PersistenceHarness,
) -> None:
    snapshot = synthetic_snapshot()
    run = _pending_run(
        snapshot.snapshot_id,
        snapshot.case_id,
        snapshot.case_version,
        snapshot.created_at + timedelta(seconds=1),
    )
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(snapshot, status=CaseStatus.READY, now=snapshot.created_at)
        stored = unit_of_work.runs.create_pending(run, expected_case_version=1)
        unit_of_work.commit()

    assert stored.version_manifest == CURRENT_GENERATION_VERSION_MANIFEST
    with persistence_harness.engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT provider, provider_version, draft_template_version, "
                "claim_template_version, output_schema_version "
                "FROM generation_runs WHERE id = :id"
            ),
            {"id": str(run.run_id)},
        ).one()
    assert tuple(row) == (
        "mock",
        "mock-provider-v2",
        "grounded-mock-v2",
        "conservative-claim-v2",
        "draft-v1",
    )


@pytest.mark.parametrize("manifest_kind", ["legacy", "mixed"])
def test_new_pending_run_rejects_noncurrent_or_mixed_version_manifest(
    persistence_harness: PersistenceHarness,
    manifest_kind: str,
) -> None:
    snapshot = synthetic_snapshot()
    current = _pending_run(
        snapshot.snapshot_id,
        snapshot.case_id,
        snapshot.case_version,
        snapshot.created_at + timedelta(seconds=1),
    )
    if manifest_kind == "legacy":
        rejected = replace(
            current,
            provider_version=LEGACY_GENERATION_VERSION_MANIFEST.provider_version,
            draft_template_version=LEGACY_GENERATION_VERSION_MANIFEST.draft_template_version,
            claim_template_version=LEGACY_GENERATION_VERSION_MANIFEST.claim_template_version,
            output_schema_version=LEGACY_GENERATION_VERSION_MANIFEST.output_schema_version,
        )
    else:
        rejected = replace(
            current,
            draft_template_version=LEGACY_GENERATION_VERSION_MANIFEST.draft_template_version,
        )

    with pytest.raises(PersistenceIntegrityError):
        with persistence_harness.factory() as unit_of_work:
            unit_of_work.cases.create(snapshot, status=CaseStatus.READY, now=snapshot.created_at)
            unit_of_work.runs.create_pending(rejected, expected_case_version=1)
            unit_of_work.commit()
    assert _row_count(persistence_harness, GenerationRunRow) == 0


def test_database_rejects_legacy_mixed_or_implicit_insert_and_manifest_mutation(
    persistence_harness: PersistenceHarness,
) -> None:
    snapshot = synthetic_snapshot()
    run = _pending_run(
        snapshot.snapshot_id,
        snapshot.case_id,
        snapshot.case_version,
        snapshot.created_at + timedelta(seconds=1),
    )
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(snapshot, status=CaseStatus.READY, now=snapshot.created_at)
        unit_of_work.runs.create_pending(run, expected_case_version=1)
        unit_of_work.commit()

    with pytest.raises(DatabaseError, match="invalid_generation_version_manifest"):
        with persistence_harness.engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO generation_runs "
                    "(id, case_id, snapshot_id, case_version, provider, provider_version, "
                    "draft_template_version, claim_template_version, output_schema_version, "
                    "status, created_at_utc, updated_at_utc) "
                    "SELECT :new_id, case_id, snapshot_id, case_version, provider, "
                    "'mock-provider-v2', 'grounded-mock-v1', 'conservative-claim-v2', "
                    "'draft-v1', 'generated', created_at_utc, updated_at_utc "
                    "FROM generation_runs WHERE id = :id"
                ),
                {"new_id": str(uuid4()), "id": str(run.run_id)},
            )

    with pytest.raises(DatabaseError, match="invalid_generation_version_manifest"):
        with persistence_harness.engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO generation_runs "
                    "(id, case_id, snapshot_id, case_version, provider, provider_version, "
                    "draft_template_version, claim_template_version, output_schema_version, "
                    "status, created_at_utc, updated_at_utc) "
                    "SELECT :new_id, case_id, snapshot_id, case_version, provider, "
                    "'mock-provider-v1', 'grounded-mock-v1', 'conservative-claim-v1', "
                    "'draft-v1', 'generated', created_at_utc, updated_at_utc "
                    "FROM generation_runs WHERE id = :id"
                ),
                {"new_id": str(uuid4()), "id": str(run.run_id)},
            )

    with pytest.raises(DatabaseError, match="invalid_generation_version_manifest"):
        with persistence_harness.engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO generation_runs "
                    "(id, case_id, snapshot_id, case_version, provider, status, "
                    "created_at_utc, updated_at_utc) "
                    "SELECT :new_id, case_id, snapshot_id, case_version, provider, "
                    "'generated', created_at_utc, updated_at_utc "
                    "FROM generation_runs WHERE id = :id"
                ),
                {"new_id": str(uuid4()), "id": str(run.run_id)},
            )

    with pytest.raises(DatabaseError, match="immutable_generation_versions"):
        with persistence_harness.engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE generation_runs SET provider_version = 'mock-provider-v1' "
                    "WHERE id = :id"
                ),
                {"id": str(run.run_id)},
            )

    with pytest.raises(DatabaseError, match="immutable_generation_provider"):
        with persistence_harness.engine.begin() as connection:
            connection.execute(
                text("UPDATE generation_runs SET provider = 'other' WHERE id = :id"),
                {"id": str(run.run_id)},
            )

    with persistence_harness.factory() as unit_of_work:
        stored = unit_of_work.runs.get(run.run_id)
    assert stored is not None
    assert stored.version_manifest == CURRENT_GENERATION_VERSION_MANIFEST


def test_repository_fails_closed_when_stored_version_manifest_is_corrupted(
    persistence_harness: PersistenceHarness,
) -> None:
    snapshot = synthetic_snapshot()
    run = _pending_run(
        snapshot.snapshot_id,
        snapshot.case_id,
        snapshot.case_version,
        snapshot.created_at + timedelta(seconds=1),
    )
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(snapshot, status=CaseStatus.READY, now=snapshot.created_at)
        unit_of_work.runs.create_pending(run, expected_case_version=1)
        unit_of_work.commit()

    # Simulate corruption below the repository and database guard boundary.
    with persistence_harness.engine.begin() as connection:
        connection.execute(text("DROP TRIGGER trg_generation_runs_versions_immutable"))
        connection.execute(
            text(
                "UPDATE generation_runs SET claim_template_version = 'unsupported-v999' "
                "WHERE id = :id"
            ),
            {"id": str(run.run_id)},
        )

    with pytest.raises(PersistenceIntegrityError):
        with persistence_harness.factory() as unit_of_work:
            unit_of_work.runs.get(run.run_id)


def test_repository_fails_closed_when_case_projection_is_tampered(
    persistence_harness: PersistenceHarness,
) -> None:
    snapshot = synthetic_snapshot()
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(snapshot, status=CaseStatus.READY, now=snapshot.created_at)
        unit_of_work.commit()
    with persistence_harness.engine.begin() as connection:
        connection.execute(
            text("UPDATE cases SET title = '변조된 합성 제목' WHERE id = :id"),
            {"id": str(snapshot.case_id)},
        )

    with pytest.raises(PersistenceIntegrityError):
        with persistence_harness.factory() as unit_of_work:
            unit_of_work.cases.get(snapshot.case_id)


def test_repository_fails_closed_when_timestamp_order_is_tampered(
    persistence_harness: PersistenceHarness,
) -> None:
    snapshot = synthetic_snapshot()
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(snapshot, status=CaseStatus.READY, now=snapshot.created_at)
        unit_of_work.commit()
    with persistence_harness.engine.begin() as connection:
        connection.execute(
            text("UPDATE cases SET updated_at_utc = '2020-01-01T00:00:00.000000Z' WHERE id = :id"),
            {"id": str(snapshot.case_id)},
        )

    with pytest.raises(PersistenceIntegrityError):
        with persistence_harness.factory() as unit_of_work:
            unit_of_work.cases.get(snapshot.case_id)


def test_artifact_metadata_rejects_windows_ads_path(
    persistence_harness: PersistenceHarness,
) -> None:
    now = datetime(2026, 7, 12, tzinfo=UTC)
    record = ArtifactMetadataRecord(
        artifact_id=uuid4(),
        run_id=uuid4(),
        case_id=uuid4(),
        snapshot_id=uuid4(),
        case_version=1,
        kind=ArtifactKind.DOCX,
        status=ArtifactStatus.COMPLETED,
        relative_path="outputs/SYNTH-CASE.docx:alternate",
        sha256="0" * 64,
        error_code=None,
        created_at=now,
        updated_at=now,
    )

    with pytest.raises(PersistenceIntegrityError):
        with persistence_harness.factory() as unit_of_work:
            unit_of_work.runs.add_artifact(record)


def test_locked_database_error_is_translated_without_sql_details(
    persistence_harness: PersistenceHarness,
) -> None:
    first = synthetic_snapshot()
    second = synthetic_snapshot(
        case_id=first.case_id,
        case_version=2,
        now=first.created_at + timedelta(minutes=1),
    )
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(first, status=CaseStatus.READY, now=first.created_at)
        unit_of_work.commit()

    locker = persistence_harness.engine.connect()
    locker.exec_driver_sql("BEGIN IMMEDIATE")
    try:
        with pytest.raises(PersistenceIntegrityError) as caught:
            with persistence_harness.factory() as unit_of_work:
                unit_of_work._session.connection().exec_driver_sql("PRAGMA busy_timeout = 1")
                unit_of_work.cases.update(
                    second,
                    expected_version=1,
                    status=CaseStatus.READY,
                    now=second.created_at,
                )
                unit_of_work.commit()
    finally:
        locker.exec_driver_sql("ROLLBACK")
        locker.close()

    assert str(caught.value) == "Stored persistence data failed an integrity check."
    with persistence_harness.factory() as unit_of_work:
        stored = unit_of_work.cases.get(first.case_id)
    assert stored is not None
    assert stored.case.version == 1


def test_case_list_sort_is_deterministic_and_payload_roundtrip_is_exact(
    persistence_harness: PersistenceHarness,
) -> None:
    earlier = synthetic_snapshot(
        now=datetime(2026, 7, 12, 1, 0, tzinfo=UTC),
        title="가 합성 사건",
        efficiency=Decimal("0.10000000000000000001"),
    )
    later = synthetic_snapshot(
        now=datetime(2026, 7, 12, 2, 0, tzinfo=UTC),
        title="나 합성 사건",
        efficiency=Decimal("99999999999999999999.99999999999999999999"),
    )
    with persistence_harness.factory() as unit_of_work:
        unit_of_work.cases.create(earlier, status=CaseStatus.READY, now=earlier.created_at)
        unit_of_work.cases.create(later, status=CaseStatus.READY, now=later.created_at)
        unit_of_work.commit()
    with persistence_harness.factory() as unit_of_work:
        cases = unit_of_work.cases.list()
        stored_earlier = unit_of_work.cases.get(earlier.case_id)
        stored_later = unit_of_work.cases.get(later.case_id)

    assert [record.case_id for record in cases] == [later.case_id, earlier.case_id]
    assert stored_earlier is not None
    assert stored_later is not None
    assert stored_earlier.latest_snapshot == earlier
    assert stored_later.latest_snapshot == later
