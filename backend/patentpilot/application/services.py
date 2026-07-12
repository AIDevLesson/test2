"""Transactional case and pending-generation use cases."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from patentpilot.application.errors import (
    CaseNotFoundError,
    CaseVersionConflictError,
    GenerationAlreadyPendingError,
    GenerationNotReadyError,
    GenerationRunNotFoundError,
    PersistenceFailureError,
)
from patentpilot.application.models import CaseDetailView, CaseListPage, PendingGenerationView
from patentpilot.domain import (
    InputSnapshot,
    ProviderKind,
    RunStatus,
    StructureInput,
    UserInventionInput,
    UserPerformanceDatum,
    validate_generation_readiness,
)
from patentpilot.ports.persistence import (
    GenerationRunRecord,
    PendingRunConflictError,
    PersistenceError,
    RecordNotFoundError,
    StoredCase,
    UnitOfWorkFactory,
    VersionConflictError,
)

Clock = Callable[[], datetime]
UuidFactory = Callable[[], UUID]


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _public_inputs(stored: StoredCase) -> UserInventionInput:
    """Return resumable user fields without internal provenance references."""

    values = stored.latest_snapshot.inputs
    smiles = values.representative_smiles.value
    performance = values.performance_data.value or ()
    return UserInventionInput(
        invention_title=values.invention_title.value,
        invention_type=values.invention_type.value,
        technical_field=values.technical_field.value,
        invention_idea=values.invention_idea.value,
        problem=values.problem.value,
        solution=values.solution.value,
        inventive_features=values.inventive_features.value or (),
        structure=StructureInput(smiles=smiles) if smiles is not None else None,
        background=values.background.value,
        synthesis_route=values.synthesis_route.value,
        expected_effects=values.expected_effects.value,
        performance_data=tuple(
            UserPerformanceDatum(
                metric=datum.metric,
                value=datum.value,
                unit=datum.unit,
                sample_label=datum.sample_label,
                measurement_conditions=datum.measurement_conditions,
            )
            for datum in performance
        ),
    )


def _detail(stored: StoredCase) -> CaseDetailView:
    readiness = validate_generation_readiness(stored.latest_snapshot)
    if (
        stored.latest_snapshot.case_id != stored.case.case_id
        or stored.latest_snapshot.case_version != stored.case.version
        or stored.case.status is not readiness.case_status
        or stored.case.title != stored.latest_snapshot.inputs.invention_title.value
    ):
        raise PersistenceFailureError()
    return CaseDetailView(
        stored_case=stored,
        public_inputs=_public_inputs(stored),
        readiness=readiness,
    )


def _snapshot(
    *,
    case_id: UUID,
    case_version: int,
    inputs: UserInventionInput,
    now: datetime,
    uuid_factory: UuidFactory,
) -> InputSnapshot:
    return InputSnapshot.from_user_input(
        case_id=case_id,
        case_version=case_version,
        user_input=inputs,
        snapshot_id=uuid_factory(),
        created_at=now,
    )


class CaseApplicationService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        *,
        clock: Clock = _utc_now,
        uuid_factory: UuidFactory = uuid4,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._uuid_factory = uuid_factory

    def create(self, inputs: UserInventionInput) -> CaseDetailView:
        now = self._clock()
        snapshot = _snapshot(
            case_id=self._uuid_factory(),
            case_version=1,
            inputs=inputs,
            now=now,
            uuid_factory=self._uuid_factory,
        )
        readiness = validate_generation_readiness(snapshot)
        try:
            with self._uow_factory() as uow:
                stored = uow.cases.create(
                    snapshot,
                    status=readiness.case_status,
                    now=now,
                )
                uow.commit()
        except PersistenceError:
            raise PersistenceFailureError() from None
        return _detail(stored)

    def list(self, *, offset: int, limit: int) -> CaseListPage:
        try:
            with self._uow_factory() as uow:
                records = uow.cases.list(offset=offset, limit=limit)
                total = uow.cases.count()
        except PersistenceError:
            raise PersistenceFailureError() from None
        return CaseListPage(
            items=records,
            offset=offset,
            limit=limit,
            total=total,
        )

    def get(self, case_id: UUID) -> CaseDetailView:
        try:
            with self._uow_factory() as uow:
                stored = uow.cases.get(case_id)
        except PersistenceError:
            raise PersistenceFailureError() from None
        if stored is None:
            raise CaseNotFoundError()
        return _detail(stored)

    def update(
        self,
        *,
        case_id: UUID,
        expected_version: int,
        inputs: UserInventionInput,
    ) -> CaseDetailView:
        now = self._clock()
        snapshot = _snapshot(
            case_id=case_id,
            case_version=expected_version + 1,
            inputs=inputs,
            now=now,
            uuid_factory=self._uuid_factory,
        )
        readiness = validate_generation_readiness(snapshot)
        try:
            with self._uow_factory() as uow:
                stored = uow.cases.update(
                    snapshot,
                    expected_version=expected_version,
                    status=readiness.case_status,
                    now=now,
                )
                uow.commit()
        except RecordNotFoundError:
            raise CaseNotFoundError() from None
        except VersionConflictError:
            raise CaseVersionConflictError() from None
        except PersistenceError:
            raise PersistenceFailureError() from None
        return _detail(stored)


class GenerationApplicationService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        *,
        clock: Clock = _utc_now,
        uuid_factory: UuidFactory = uuid4,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._uuid_factory = uuid_factory

    def request_pending(
        self,
        *,
        case_id: UUID,
        expected_version: int,
    ) -> PendingGenerationView:
        now = self._clock()
        try:
            with self._uow_factory() as uow:
                stored = uow.cases.get(case_id)
                if stored is None:
                    raise CaseNotFoundError()
                if stored.case.version != expected_version:
                    raise CaseVersionConflictError()
                if (
                    stored.latest_snapshot.case_id != stored.case.case_id
                    or stored.latest_snapshot.case_version != stored.case.version
                ):
                    raise PersistenceFailureError()
                readiness = validate_generation_readiness(stored.latest_snapshot)
                if not readiness.can_generate:
                    raise GenerationNotReadyError(readiness.findings)
                requested = GenerationRunRecord(
                    run_id=self._uuid_factory(),
                    case_id=stored.case.case_id,
                    snapshot_id=stored.latest_snapshot.snapshot_id,
                    case_version=stored.case.version,
                    provider=ProviderKind.MOCK,
                    status=RunStatus.PENDING,
                    created_at=now,
                    updated_at=now,
                )
                run = uow.runs.create_pending(
                    requested,
                    expected_case_version=expected_version,
                )
                uow.commit()
        except (CaseNotFoundError, CaseVersionConflictError, GenerationNotReadyError):
            raise
        except RecordNotFoundError:
            raise CaseNotFoundError() from None
        except VersionConflictError:
            raise CaseVersionConflictError() from None
        except PendingRunConflictError:
            raise GenerationAlreadyPendingError() from None
        except PersistenceError:
            raise PersistenceFailureError() from None
        return PendingGenerationView(run=run)

    def get(self, run_id: UUID) -> PendingGenerationView:
        try:
            with self._uow_factory() as uow:
                run = uow.runs.get(run_id)
        except PersistenceError:
            raise PersistenceFailureError() from None
        if run is None:
            raise GenerationRunNotFoundError()
        if run.status is not RunStatus.PENDING:
            raise PersistenceFailureError()
        return PendingGenerationView(run=run)


@dataclass(frozen=True, slots=True)
class ApplicationServices:
    cases: CaseApplicationService
    generations: GenerationApplicationService


def build_application_services(
    uow_factory: UnitOfWorkFactory,
    *,
    clock: Clock = _utc_now,
    uuid_factory: UuidFactory = uuid4,
) -> ApplicationServices:
    return ApplicationServices(
        cases=CaseApplicationService(uow_factory, clock=clock, uuid_factory=uuid_factory),
        generations=GenerationApplicationService(
            uow_factory,
            clock=clock,
            uuid_factory=uuid_factory,
        ),
    )
