"""Raw user input and server-created immutable snapshot contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal, cast
from uuid import UUID, uuid4

from pydantic import (
    AfterValidator,
    AwareDatetime,
    Field,
    field_validator,
    model_validator,
)

from patentpilot.domain.base import (
    MAX_COLLECTION_LENGTH,
    MAX_SHORT_TEXT_LENGTH,
    MAX_SMILES_LENGTH,
    MAX_TEXT_LENGTH,
    SHA256_PATTERN,
    DomainModel,
    StrictPositiveInt,
    require_non_blank,
    require_substantive_text,
    text_for_matching,
    value_sha256,
)
from patentpilot.domain.enums import (
    DocumentLanguage,
    InventionType,
    Jurisdiction,
    PerformanceMetric,
    PriorArtStatus,
    ProvenanceStatus,
    Strategy,
    StructureValidationStatus,
)
from patentpilot.domain.provenance import InputFieldReference, Provenance
from patentpilot.domain.structures import (
    STRUCTURE_SOURCE_FIELD_PATH,
    NonValidStructureAssessment,
    StructureAssessmentOutcome,
    StructureAssessmentResult,
    ValidStructureAssessment,
)

FeatureText = Annotated[
    str,
    Field(min_length=1, max_length=MAX_TEXT_LENGTH),
    AfterValidator(require_substantive_text),
]
SnapshotShortText = Annotated[
    str,
    Field(min_length=1, max_length=MAX_SHORT_TEXT_LENGTH),
    AfterValidator(require_substantive_text),
]
SnapshotText = Annotated[
    str,
    Field(min_length=1, max_length=MAX_TEXT_LENGTH),
    AfterValidator(require_substantive_text),
]
SnapshotUnitText = Annotated[
    str,
    Field(min_length=1, max_length=MAX_SHORT_TEXT_LENGTH),
    AfterValidator(require_non_blank),
]
SnapshotSmiles = Annotated[
    str,
    Field(min_length=1, max_length=MAX_SMILES_LENGTH),
    AfterValidator(require_non_blank),
]
FeatureTuple = Annotated[
    tuple[FeatureText, ...],
    Field(max_length=MAX_COLLECTION_LENGTH),
]
ReportedDecimal = Annotated[
    Decimal,
    Field(allow_inf_nan=False, max_digits=40, decimal_places=20),
]
PERFORMANCE_UNIT_ALLOWLIST = {
    PerformanceMetric.EFFICIENCY: frozenset({"%", "cd/A", "lm/W"}),
    PerformanceMetric.COLOR_COORDINATE_X: frozenset({"coordinate"}),
    PerformanceMetric.COLOR_COORDINATE_Y: frozenset({"coordinate"}),
    PerformanceMetric.DRIVING_VOLTAGE: frozenset({"V"}),
    PerformanceMetric.LIFETIME: frozenset({"h", "시간"}),
    PerformanceMetric.YIELD: frozenset({"%"}),
    PerformanceMetric.NMR: frozenset({"ppm", "MHz", "Hz"}),
    PerformanceMetric.MASS_SPECTROMETRY: frozenset({"m/z"}),
}


class StructureInput(DomainModel):
    """Untrusted public structure input; it cannot assert validation state."""

    smiles: str = Field(min_length=1, max_length=MAX_SMILES_LENGTH)

    @field_validator("smiles")
    @classmethod
    def validate_smiles_text(cls, value: str) -> str:
        return require_non_blank(value)


class UserPerformanceDatum(DomainModel):
    metric: PerformanceMetric
    value: ReportedDecimal
    unit: str = Field(min_length=1, max_length=MAX_SHORT_TEXT_LENGTH)
    sample_label: str | None = Field(default=None, max_length=MAX_SHORT_TEXT_LENGTH)
    measurement_conditions: str | None = Field(default=None, max_length=MAX_TEXT_LENGTH)

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value: str) -> str:
        return require_non_blank(value)

    @field_validator("sample_label")
    @classmethod
    def validate_sample_label(cls, value: str | None) -> str | None:
        return None if value is None else require_substantive_text(value)

    @field_validator("measurement_conditions")
    @classmethod
    def validate_measurement_conditions(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return require_substantive_text(value)

    @model_validator(mode="after")
    def validate_metric_unit(self) -> UserPerformanceDatum:
        allowed_units = PERFORMANCE_UNIT_ALLOWLIST.get(self.metric)
        if allowed_units is not None and self.unit not in allowed_units:
            raise ValueError("Performance unit is not canonical for its metric.")
        return self


class UserInventionInput(DomainModel):
    """Partial-save DTO accepted at the public trust boundary."""

    invention_title: str | None = Field(default=None, max_length=MAX_SHORT_TEXT_LENGTH)
    invention_type: InventionType | None = None
    technical_field: str | None = Field(default=None, max_length=MAX_TEXT_LENGTH)
    invention_idea: str | None = Field(default=None, max_length=MAX_TEXT_LENGTH)
    problem: str | None = Field(default=None, max_length=MAX_TEXT_LENGTH)
    solution: str | None = Field(default=None, max_length=MAX_TEXT_LENGTH)
    inventive_features: tuple[FeatureText, ...] = Field(
        default=(), max_length=MAX_COLLECTION_LENGTH
    )
    structure: StructureInput | None = None
    background: str | None = Field(default=None, max_length=MAX_TEXT_LENGTH)
    synthesis_route: str | None = Field(default=None, max_length=MAX_TEXT_LENGTH)
    expected_effects: str | None = Field(default=None, max_length=MAX_TEXT_LENGTH)
    performance_data: tuple[UserPerformanceDatum, ...] = Field(
        default=(), max_length=MAX_COLLECTION_LENGTH
    )

    @field_validator(
        "invention_title",
        "technical_field",
        "invention_idea",
        "problem",
        "solution",
        "background",
        "synthesis_route",
        "expected_effects",
    )
    @classmethod
    def validate_optional_text(cls, value: str | None) -> str | None:
        return None if value is None else require_substantive_text(value)

    @field_validator("inventive_features")
    @classmethod
    def validate_features(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(require_substantive_text(item) for item in value)


class PerformanceDatum(DomainModel):
    datum_id: UUID
    metric: PerformanceMetric
    value: ReportedDecimal
    unit: SnapshotUnitText
    sample_label: SnapshotShortText | None = None
    measurement_conditions: SnapshotText | None = None

    @model_validator(mode="after")
    def validate_metric_unit(self) -> PerformanceDatum:
        allowed_units = PERFORMANCE_UNIT_ALLOWLIST.get(self.metric)
        if allowed_units is not None and self.unit not in allowed_units:
            raise ValueError("Performance unit is not canonical for its metric.")
        return self


class InputValue[T](DomainModel):
    value: T | None = None
    provenance: Provenance

    @model_validator(mode="after")
    def validate_input_provenance(self) -> InputValue[T]:
        if self.value is None:
            if self.provenance.status is not ProvenanceStatus.MISSING_INPUT:
                raise ValueError("Missing input must use missing_input provenance.")
        elif self.provenance.status is not ProvenanceStatus.USER_CONFIRMED:
            raise ValueError("Provided user input must use user_confirmed provenance.")
        return self


class InventionInputs(DomainModel):
    invention_title: InputValue[SnapshotShortText]
    invention_type: InputValue[InventionType]
    technical_field: InputValue[SnapshotText]
    invention_idea: InputValue[SnapshotText]
    problem: InputValue[SnapshotText]
    solution: InputValue[SnapshotText]
    inventive_features: InputValue[FeatureTuple]
    representative_smiles: InputValue[SnapshotSmiles]
    background: InputValue[SnapshotText]
    synthesis_route: InputValue[SnapshotText]
    expected_effects: InputValue[SnapshotText]
    performance_data: InputValue[
        Annotated[tuple[PerformanceDatum, ...], Field(max_length=MAX_COLLECTION_LENGTH)]
    ]


def _canonical_input_references(
    *,
    case_id: UUID,
    snapshot_id: UUID,
    field_name: str,
    value: object | None,
) -> tuple[InputFieldReference, ...]:
    if value is None:
        return ()

    is_collection = isinstance(value, tuple)
    items: tuple[object, ...] = cast(tuple[object, ...], value) if is_collection else (value,)
    return tuple(
        InputFieldReference(
            case_id=case_id,
            snapshot_id=snapshot_id,
            field_path=f"/{field_name}/{index}" if is_collection else f"/{field_name}",
            value_sha256=value_sha256(
                item.model_dump(mode="json") if isinstance(item, DomainModel) else item
            ),
        )
        for index, item in enumerate(items)
    )


def _input_value[T](
    *,
    case_id: UUID,
    snapshot_id: UUID,
    field_name: str,
    value: T | None,
) -> InputValue[T]:
    if value is None or (isinstance(value, tuple) and not value):
        return InputValue(value=None, provenance=Provenance(status=ProvenanceStatus.MISSING_INPUT))

    references = _canonical_input_references(
        case_id=case_id,
        snapshot_id=snapshot_id,
        field_name=field_name,
        value=cast(object, value),
    )
    return InputValue(
        value=value,
        provenance=Provenance(
            status=ProvenanceStatus.USER_CONFIRMED,
            source_references=references,
        ),
    )


class InputSnapshot(DomainModel):
    snapshot_id: UUID
    case_id: UUID
    case_version: StrictPositiveInt
    schema_version: Literal["input-v1"] = "input-v1"
    jurisdiction: Literal[Jurisdiction.KR] = Jurisdiction.KR
    document_language: Literal[DocumentLanguage.KO] = DocumentLanguage.KO
    strategy: Literal[Strategy.REGISTRABILITY_FIRST] = Strategy.REGISTRABILITY_FIRST
    prior_art_status: Literal[PriorArtStatus.NOT_SEARCHED] = PriorArtStatus.NOT_SEARCHED
    inputs: InventionInputs
    created_at: AwareDatetime

    @classmethod
    def from_user_input(
        cls,
        *,
        case_id: UUID,
        case_version: int,
        user_input: UserInventionInput,
        snapshot_id: UUID | None = None,
        created_at: datetime | None = None,
    ) -> InputSnapshot:
        active_snapshot_id = snapshot_id or uuid4()
        performance_data = tuple(
            PerformanceDatum(
                datum_id=uuid4(),
                metric=datum.metric,
                value=datum.value,
                unit=datum.unit,
                sample_label=datum.sample_label,
                measurement_conditions=datum.measurement_conditions,
            )
            for datum in user_input.performance_data
        )
        values: dict[str, object] = {
            "invention_title": user_input.invention_title,
            "invention_type": user_input.invention_type,
            "technical_field": user_input.technical_field,
            "invention_idea": user_input.invention_idea,
            "problem": user_input.problem,
            "solution": user_input.solution,
            "inventive_features": user_input.inventive_features,
            "representative_smiles": (
                user_input.structure.smiles if user_input.structure is not None else None
            ),
            "background": user_input.background,
            "synthesis_route": user_input.synthesis_route,
            "expected_effects": user_input.expected_effects,
            "performance_data": performance_data,
        }
        inputs = InventionInputs.model_validate(
            {
                field_name: _input_value(
                    case_id=case_id,
                    snapshot_id=active_snapshot_id,
                    field_name=field_name,
                    value=value,
                )
                for field_name, value in values.items()
            }
        )
        return cls(
            snapshot_id=active_snapshot_id,
            case_id=case_id,
            case_version=case_version,
            inputs=inputs,
            created_at=created_at or datetime.now(UTC),
        )

    @model_validator(mode="after")
    def validate_input_reference_scope(self) -> InputSnapshot:
        for field_name in type(self.inputs).model_fields:
            input_value = getattr(self.inputs, field_name)
            actual_references = input_value.provenance.source_references
            if not all(
                isinstance(reference, InputFieldReference) for reference in actual_references
            ):
                raise ValueError("Input values may only reference input snapshot fields.")
            expected_references = _canonical_input_references(
                case_id=self.case_id,
                snapshot_id=self.snapshot_id,
                field_name=field_name,
                value=input_value.value,
            )
            if actual_references != expected_references:
                raise ValueError("Input references must exactly match their immutable values.")
        performance_data = self.inputs.performance_data.value or ()
        datum_ids = tuple(datum.datum_id for datum in performance_data)
        if len(datum_ids) != len(set(datum_ids)):
            raise ValueError("Performance datum identities must be unique within a snapshot.")
        return self

    def input_references(self) -> tuple[InputFieldReference, ...]:
        references: list[InputFieldReference] = []
        for field_name in type(self.inputs).model_fields:
            input_value = getattr(self.inputs, field_name)
            references.extend(
                reference
                for reference in input_value.provenance.source_references
                if isinstance(reference, InputFieldReference)
            )
        return tuple(references)

    def representative_smiles_reference(self) -> InputFieldReference | None:
        """Return the one exact current source reference for user-provided SMILES."""

        input_value = self.inputs.representative_smiles
        if input_value.value is None:
            return None
        references = input_value.provenance.source_references
        if len(references) != 1 or not isinstance(references[0], InputFieldReference):
            raise ValueError("Representative SMILES source binding is invalid.")
        reference = references[0]
        if reference.field_path != STRUCTURE_SOURCE_FIELD_PATH or not self.reference_is_current(
            reference
        ):
            raise ValueError("Representative SMILES source binding is invalid.")
        return reference

    def value_for_reference(self, reference: InputFieldReference) -> object | None:
        if reference.case_id != self.case_id or reference.snapshot_id != self.snapshot_id:
            return None
        parts = reference.field_path.removeprefix("/").split("/")
        if not parts or parts[0] not in type(self.inputs).model_fields:
            return None
        input_value = cast(InputValue[object], getattr(self.inputs, parts[0]))
        value: object | None = input_value.value
        if isinstance(value, tuple):
            if len(parts) != 2:
                return None
            if not isinstance(value, tuple) or not parts[1].isdigit():
                return None
            index = int(parts[1])
            if parts[1] != str(index):
                return None
            if index >= len(value):
                return None
            return cast(object, value[index])
        if len(parts) != 1:
            return None
        return value

    def reference_is_current(self, reference: InputFieldReference) -> bool:
        if reference not in self.input_references():
            return False
        value = self.value_for_reference(reference)
        if value is None:
            return False
        serialized = value.model_dump(mode="json") if isinstance(value, DomainModel) else value
        return value_sha256(serialized) == reference.value_sha256

    def reference_text(self, reference: InputFieldReference) -> str:
        value = self.value_for_reference(reference)
        return text_for_matching(value) if value is not None else ""

    def user_text(self) -> str:
        return " ".join(self.reference_text(reference) for reference in self.input_references())


class StructureAssessment(DomainModel):
    """Trusted server-side result; public input schemas must never accept this model."""

    case_id: UUID
    snapshot_id: UUID
    source_reference: InputFieldReference
    smiles_sha256: str = Field(pattern=SHA256_PATTERN)
    status: StructureValidationStatus
    assessed_at: AwareDatetime

    @model_validator(mode="after")
    def validate_source_binding(self) -> StructureAssessment:
        if (
            self.source_reference.case_id != self.case_id
            or self.source_reference.snapshot_id != self.snapshot_id
            or self.source_reference.field_path != STRUCTURE_SOURCE_FIELD_PATH
            or self.source_reference.value_sha256 != self.smiles_sha256
        ):
            raise ValueError("Structure assessment source binding is inconsistent.")
        return self

    @classmethod
    def pending_for(cls, snapshot: InputSnapshot) -> StructureAssessment:
        smiles = snapshot.inputs.representative_smiles.value
        source_reference = snapshot.representative_smiles_reference()
        if smiles is None or source_reference is None:
            raise ValueError("A structure assessment requires user-provided SMILES.")
        return cls(
            case_id=snapshot.case_id,
            snapshot_id=snapshot.snapshot_id,
            source_reference=source_reference,
            smiles_sha256=source_reference.value_sha256,
            status=StructureValidationStatus.NOT_VALIDATED,
            assessed_at=datetime.now(UTC),
        )

    @classmethod
    def from_result(
        cls,
        result: StructureAssessmentResult,
        *,
        assessed_at: datetime | None = None,
    ) -> StructureAssessment:
        """Project a typed result to legacy status; this is not readiness authority."""

        if isinstance(result, ValidStructureAssessment):
            result = ValidStructureAssessment.model_validate(result)
            status = StructureValidationStatus.VALID
        elif isinstance(result, NonValidStructureAssessment):
            result = NonValidStructureAssessment.model_validate(result)
            status = (
                StructureValidationStatus.AMBIGUOUS
                if result.outcome is StructureAssessmentOutcome.AMBIGUOUS
                else StructureValidationStatus.INVALID
            )
        else:  # pragma: no cover - closed union defense for untyped callers
            raise TypeError("Unsupported structure assessment result.")
        return cls(
            case_id=result.case_id,
            snapshot_id=result.snapshot_id,
            source_reference=result.source_reference,
            smiles_sha256=result.source_reference.value_sha256,
            status=status,
            assessed_at=assessed_at or datetime.now(UTC),
        )

    def matches(self, snapshot: InputSnapshot) -> bool:
        smiles = snapshot.inputs.representative_smiles.value
        try:
            source_reference = snapshot.representative_smiles_reference()
        except ValueError:
            return False
        return (
            smiles is not None
            and source_reference is not None
            and self.case_id == snapshot.case_id
            and self.snapshot_id == snapshot.snapshot_id
            and self.source_reference == source_reference
            and self.smiles_sha256 == source_reference.value_sha256
            and self.smiles_sha256 == value_sha256(smiles)
        )
