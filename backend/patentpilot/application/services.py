"""Transactional case and pending-generation use cases."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from patentpilot.application.errors import (
    ArtifactExportError,
    ArtifactNotFoundError,
    CaseNotFoundError,
    CaseVersionConflictError,
    GenerationAlreadyPendingError,
    GenerationExecutionError,
    GenerationNotReadyError,
    GenerationRunNotFoundError,
    GenerationVersionUnsupportedError,
    PersistenceFailureError,
)
from patentpilot.application.generation_profiles import (
    GenerationPipeline,
    GenerationProfileRegistry,
)
from patentpilot.application.models import (
    ArtifactView,
    CaseDetailView,
    CaseListPage,
    DownloadedArtifactView,
    GenerationView,
)
from patentpilot.domain import (
    DraftBundle,
    GenerationReadiness,
    InputSnapshot,
    RenderedPng,
    RunStatus,
    StructureInput,
    UserInventionInput,
    UserPerformanceDatum,
    ValidStructureAssessment,
    validate_generation_readiness,
)
from patentpilot.domain.generation_versions import (
    CURRENT_GENERATION_VERSION_MANIFEST,
    LEGACY_GENERATION_VERSION_MANIFEST,
)
from patentpilot.ports.chemistry import ChemistryService
from patentpilot.ports.documents import (
    ArtifactStorageError,
    ArtifactStore,
    DocumentArtifact,
    DocumentExporter,
    DocumentExportError,
)
from patentpilot.ports.generation import (
    ClaimService,
    DraftGenerationError,
    DraftProvider,
)
from patentpilot.ports.persistence import (
    ArtifactKind,
    ArtifactMetadataRecord,
    ArtifactStatus,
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


def _readiness(snapshot: InputSnapshot, chemistry: ChemistryService) -> GenerationReadiness:
    assessment = chemistry.assess(snapshot)
    return validate_generation_readiness(
        snapshot,
        assessment,
        structure_assessment_resolver=chemistry.assess,
    )


def _detail(stored: StoredCase, chemistry: ChemistryService) -> CaseDetailView:
    readiness = _readiness(stored.latest_snapshot, chemistry)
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
        chemistry: ChemistryService,
        *,
        clock: Clock = _utc_now,
        uuid_factory: UuidFactory = uuid4,
    ) -> None:
        self._uow_factory = uow_factory
        self._chemistry = chemistry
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
        readiness = _readiness(snapshot, self._chemistry)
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
        return _detail(stored, self._chemistry)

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
        return _detail(stored, self._chemistry)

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
        readiness = _readiness(snapshot, self._chemistry)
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
        return _detail(stored, self._chemistry)


class GenerationApplicationService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        chemistry: ChemistryService,
        profiles: GenerationProfileRegistry,
        artifacts: ArtifactStore,
        *,
        clock: Clock = _utc_now,
        uuid_factory: UuidFactory = uuid4,
    ) -> None:
        self._uow_factory = uow_factory
        self._chemistry = chemistry
        self._profiles = profiles
        self._artifacts = artifacts
        self._clock = clock
        self._uuid_factory = uuid_factory

    def _pipeline_for_run(self, run: GenerationRunRecord) -> GenerationPipeline:
        try:
            manifest = run.version_manifest
        except ValueError:
            raise GenerationVersionUnsupportedError() from None
        return self._profiles.resolve(manifest)

    def _draft(
        self,
        snapshot: InputSnapshot,
        run_id: UUID,
        pipeline: GenerationPipeline,
    ) -> DraftBundle:
        assessment = self._chemistry.assess(snapshot)
        readiness = validate_generation_readiness(
            snapshot,
            assessment,
            structure_assessment_resolver=self._chemistry.assess,
        )
        if not readiness.can_generate:
            raise GenerationNotReadyError(readiness.findings)
        try:
            bundle = pipeline.provider.generate(snapshot, run_id=run_id)
            populated = pipeline.claims.populate(
                snapshot,
                bundle,
                structure_assessment=(
                    assessment if isinstance(assessment, ValidStructureAssessment) else None
                ),
                structure_assessment_resolver=self._chemistry.assess,
            )
            if (
                populated.provider is not pipeline.version_manifest.provider
                or populated.schema_version != pipeline.version_manifest.output_schema_version
            ):
                raise DraftGenerationError("Generated output version metadata does not match.")
            return populated
        except DraftGenerationError:
            raise GenerationExecutionError() from None

    def _transition(
        self,
        run_id: UUID,
        expected_status: RunStatus,
        target_status: RunStatus,
    ) -> GenerationRunRecord:
        try:
            with self._uow_factory() as uow:
                run = uow.runs.update_status(
                    run_id,
                    expected_status=expected_status,
                    target_status=target_status,
                    now=self._clock(),
                )
                uow.commit()
        except RecordNotFoundError:
            raise GenerationRunNotFoundError() from None
        except PersistenceError:
            raise PersistenceFailureError() from None
        return run

    def request_and_generate(
        self,
        *,
        case_id: UUID,
        expected_version: int,
    ) -> GenerationView:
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
                readiness = _readiness(stored.latest_snapshot, self._chemistry)
                if not readiness.can_generate:
                    raise GenerationNotReadyError(readiness.findings)
                requested = GenerationRunRecord(
                    run_id=self._uuid_factory(),
                    case_id=stored.case.case_id,
                    snapshot_id=stored.latest_snapshot.snapshot_id,
                    case_version=stored.case.version,
                    provider=self._profiles.current.version_manifest.provider,
                    provider_version=self._profiles.current.version_manifest.provider_version,
                    draft_template_version=(
                        self._profiles.current.version_manifest.draft_template_version
                    ),
                    claim_template_version=(
                        self._profiles.current.version_manifest.claim_template_version
                    ),
                    output_schema_version=(
                        self._profiles.current.version_manifest.output_schema_version
                    ),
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
        try:
            draft = self._draft(stored.latest_snapshot, run.run_id, self._profiles.current)
        except (GenerationNotReadyError, GenerationExecutionError):
            self._transition(run.run_id, RunStatus.PENDING, RunStatus.VALIDATION_FAILED)
            raise
        except Exception:
            self._transition(run.run_id, RunStatus.PENDING, RunStatus.VALIDATION_FAILED)
            raise GenerationExecutionError() from None
        self._transition(run.run_id, RunStatus.PENDING, RunStatus.GENERATED)
        validated = self._transition(run.run_id, RunStatus.GENERATED, RunStatus.VALIDATED)
        return GenerationView(run=validated, draft=draft)

    def _load_run_snapshot(self, run_id: UUID) -> tuple[GenerationRunRecord, InputSnapshot]:
        try:
            with self._uow_factory() as uow:
                run = uow.runs.get(run_id)
                snapshot = None if run is None else uow.cases.get_snapshot(run.snapshot_id)
        except PersistenceError:
            raise PersistenceFailureError() from None
        if run is None or snapshot is None:
            raise GenerationRunNotFoundError()
        if (
            snapshot.case_id != run.case_id
            or snapshot.snapshot_id != run.snapshot_id
            or snapshot.case_version != run.case_version
        ):
            raise PersistenceFailureError()
        return run, snapshot

    def get(self, run_id: UUID) -> GenerationView:
        run, snapshot = self._load_run_snapshot(run_id)
        pipeline = self._pipeline_for_run(run)
        draft = (
            self._draft(snapshot, run_id, pipeline)
            if run.status in {RunStatus.VALIDATED, RunStatus.EXPORTED}
            else None
        )
        return GenerationView(run=run, draft=draft)

    def export_docx(self, run_id: UUID) -> ArtifactView:
        run, snapshot = self._load_run_snapshot(run_id)
        if run.status not in {RunStatus.VALIDATED, RunStatus.EXPORTED}:
            raise ArtifactExportError()
        pipeline = self._pipeline_for_run(run)
        draft = self._draft(snapshot, run_id, pipeline)
        try:
            with self._uow_factory() as uow:
                existing = uow.runs.get_artifact_for_run(run_id)
        except PersistenceError:
            raise PersistenceFailureError() from None
        if existing is not None:
            if run.status is RunStatus.EXPORTED and existing.status is ArtifactStatus.COMPLETED:
                return ArtifactView(metadata=existing)
            raise PersistenceFailureError()
        if run.status is not RunStatus.VALIDATED:
            raise PersistenceFailureError()

        try:
            assessment = self._chemistry.assess(snapshot)
            depiction = (
                self._chemistry.depict_png(snapshot, assessment)
                if isinstance(assessment, ValidStructureAssessment)
                else None
            )
            if depiction is not None and not isinstance(depiction, RenderedPng):
                raise DocumentExportError()
            content = pipeline.exporter.export(snapshot, draft, depiction=depiction)
            artifact = self._artifacts.write_docx(
                content,
                artifact_id=self._uuid_factory(),
            )
        except (ArtifactStorageError, DocumentExportError):
            self._transition(run_id, RunStatus.VALIDATED, RunStatus.EXPORT_FAILED)
            raise ArtifactExportError() from None

        now = self._clock()
        metadata = ArtifactMetadataRecord(
            artifact_id=artifact.artifact_id,
            run_id=run.run_id,
            case_id=run.case_id,
            snapshot_id=run.snapshot_id,
            case_version=run.case_version,
            kind=ArtifactKind.DOCX,
            status=ArtifactStatus.COMPLETED,
            relative_path=artifact.relative_path,
            sha256=artifact.sha256,
            error_code=None,
            created_at=now,
            updated_at=now,
        )
        try:
            with self._uow_factory() as uow:
                uow.runs.add_artifact(metadata)
                uow.runs.update_status(
                    run_id,
                    expected_status=RunStatus.VALIDATED,
                    target_status=RunStatus.EXPORTED,
                    now=now,
                )
                uow.commit()
        except PersistenceError:
            raise PersistenceFailureError() from None
        return ArtifactView(metadata=metadata)

    def download(self, artifact_id: UUID) -> DownloadedArtifactView:
        try:
            with self._uow_factory() as uow:
                metadata = uow.runs.get_artifact(artifact_id)
                run = None if metadata is None else uow.runs.get(metadata.run_id)
                snapshot = None if run is None else uow.cases.get_snapshot(run.snapshot_id)
        except PersistenceError:
            raise PersistenceFailureError() from None
        if (
            metadata is None
            or metadata.status is not ArtifactStatus.COMPLETED
            or metadata.relative_path != f"{artifact_id}.docx"
            or metadata.sha256 is None
        ):
            raise ArtifactNotFoundError()
        if (
            run is None
            or snapshot is None
            or run.status is not RunStatus.EXPORTED
            or metadata.run_id != run.run_id
            or snapshot.case_id != run.case_id
            or snapshot.snapshot_id != run.snapshot_id
            or snapshot.case_version != run.case_version
        ):
            raise PersistenceFailureError()
        pipeline = self._pipeline_for_run(run)
        self._draft(snapshot, run.run_id, pipeline)
        try:
            content = self._artifacts.read_docx(
                artifact_id=artifact_id,
                expected_sha256=metadata.sha256,
            )
        except ArtifactStorageError:
            raise ArtifactNotFoundError() from None
        artifact = DocumentArtifact(
            artifact_id=artifact_id,
            relative_path=metadata.relative_path,
            absolute_path=Path(metadata.relative_path),
            sha256=metadata.sha256,
            size_bytes=len(content),
        )
        return DownloadedArtifactView(artifact=artifact, content=content)


@dataclass(frozen=True, slots=True)
class ApplicationServices:
    cases: CaseApplicationService
    generations: GenerationApplicationService


def build_application_services(
    uow_factory: UnitOfWorkFactory,
    chemistry: ChemistryService,
    provider: DraftProvider,
    claims: ClaimService,
    exporter: DocumentExporter,
    artifacts: ArtifactStore,
    *,
    legacy_provider: DraftProvider | None = None,
    legacy_claims: ClaimService | None = None,
    legacy_exporter: DocumentExporter | None = None,
    clock: Clock = _utc_now,
    uuid_factory: UuidFactory = uuid4,
) -> ApplicationServices:
    legacy_parts = (legacy_provider, legacy_claims, legacy_exporter)
    if any(part is None for part in legacy_parts) and any(
        part is not None for part in legacy_parts
    ):
        raise ValueError("Legacy generation provider, claims and exporter must be paired.")
    current_pipeline = GenerationPipeline(
        version_manifest=CURRENT_GENERATION_VERSION_MANIFEST,
        provider=provider,
        claims=claims,
        exporter=exporter,
    )
    legacy_pipeline = (
        GenerationPipeline(
            version_manifest=LEGACY_GENERATION_VERSION_MANIFEST,
            provider=legacy_provider,
            claims=legacy_claims,
            exporter=legacy_exporter,
        )
        if legacy_provider is not None and legacy_claims is not None and legacy_exporter is not None
        else None
    )
    profiles = GenerationProfileRegistry(current_pipeline, legacy_pipeline)
    return ApplicationServices(
        cases=CaseApplicationService(
            uow_factory,
            chemistry,
            clock=clock,
            uuid_factory=uuid_factory,
        ),
        generations=GenerationApplicationService(
            uow_factory,
            chemistry,
            profiles,
            artifacts,
            clock=clock,
            uuid_factory=uuid_factory,
        ),
    )
