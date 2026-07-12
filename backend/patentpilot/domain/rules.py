"""Deterministic readiness and state rules approved by DEC-024."""

from __future__ import annotations

from collections.abc import Callable

from pydantic import Field

from patentpilot.domain.base import DomainModel
from patentpilot.domain.enums import (
    CaseStatus,
    InventionType,
    RunStatus,
)
from patentpilot.domain.findings import ValidationFinding, blocking_finding
from patentpilot.domain.inputs import InputSnapshot
from patentpilot.domain.structures import (
    NonValidStructureAssessment,
    StructureAssessmentResult,
    ValidStructureAssessment,
)

# This callable must rerun trusted chemistry assessment from the supplied snapshot.
StructureAssessmentResolver = Callable[
    [InputSnapshot],
    StructureAssessmentResult | None,
]

REQUIRED_GENERATION_FIELDS = (
    "invention_type",
    "technical_field",
    "invention_idea",
    "problem",
    "solution",
)

STRUCTURE_REQUIRED_TYPES = {
    InventionType.NEW_COMPOUND,
    InventionType.SUBSTITUENT_SCOPE,
}

_RUN_TRANSITIONS = {
    RunStatus.PENDING: frozenset({RunStatus.GENERATED, RunStatus.VALIDATION_FAILED}),
    RunStatus.GENERATED: frozenset({RunStatus.VALIDATED, RunStatus.VALIDATION_FAILED}),
    RunStatus.VALIDATED: frozenset(
        {RunStatus.EXPORTED, RunStatus.EXPORT_FAILED, RunStatus.VALIDATION_FAILED}
    ),
    RunStatus.EXPORT_FAILED: frozenset({RunStatus.EXPORTED}),
    RunStatus.VALIDATION_FAILED: frozenset(),
    RunStatus.EXPORTED: frozenset(),
}


class GenerationReadiness(DomainModel):
    case_status: CaseStatus
    findings: tuple[ValidationFinding, ...] = Field(default=(), max_length=20)

    @property
    def can_generate(self) -> bool:
        return self.case_status is CaseStatus.READY and not self.findings


def _missing_field_finding(snapshot: InputSnapshot, field_name: str) -> ValidationFinding:
    return blocking_finding(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        rule_id="VAL-INPUT-001",
        field_path=f"/inputs/{field_name}",
        code="REQUIRED_INPUT_MISSING",
        message_key="required_input_missing",
    )


def validate_generation_readiness(
    snapshot: InputSnapshot,
    structure_assessment: StructureAssessmentResult | None = None,
    *,
    structure_assessment_resolver: StructureAssessmentResolver | None = None,
) -> GenerationReadiness:
    """Return blockers; valid chemistry requires equality with a trusted reassessment."""

    assessment_is_current = False
    verified_valid_assessment = False
    if isinstance(structure_assessment, ValidStructureAssessment):
        try:
            structure_assessment = ValidStructureAssessment.model_validate(structure_assessment)
            current_reference = snapshot.representative_smiles_reference()
            assessment_is_current = (
                current_reference is not None
                and structure_assessment.case_id == snapshot.case_id
                and structure_assessment.snapshot_id == snapshot.snapshot_id
                and structure_assessment.source_reference == current_reference
                and snapshot.reference_is_current(current_reference)
            )
            resolved = (
                structure_assessment_resolver(snapshot)
                if structure_assessment_resolver is not None
                else None
            )
            verified_valid_assessment = (
                isinstance(resolved, ValidStructureAssessment)
                and ValidStructureAssessment.model_validate(resolved) == structure_assessment
            )
        except Exception:
            assessment_is_current = False
            verified_valid_assessment = False
    elif isinstance(structure_assessment, NonValidStructureAssessment):
        try:
            structure_assessment = NonValidStructureAssessment.model_validate(structure_assessment)
            current_reference = snapshot.representative_smiles_reference()
            assessment_is_current = (
                current_reference is not None
                and structure_assessment.case_id == snapshot.case_id
                and structure_assessment.snapshot_id == snapshot.snapshot_id
                and structure_assessment.source_reference == current_reference
                and snapshot.reference_is_current(current_reference)
            )
        except Exception:
            assessment_is_current = False

    findings: list[ValidationFinding] = []
    for field_name in REQUIRED_GENERATION_FIELDS:
        if getattr(snapshot.inputs, field_name).value is None:
            findings.append(_missing_field_finding(snapshot, field_name))

    features = snapshot.inputs.inventive_features.value
    if not features:
        findings.append(
            blocking_finding(
                case_id=snapshot.case_id,
                snapshot_id=snapshot.snapshot_id,
                rule_id="VAL-INPUT-002",
                field_path="/inputs/inventive_features",
                code="INVENTIVE_FEATURE_REQUIRED",
                message_key="inventive_feature_required",
            )
        )

    invention_type = snapshot.inputs.invention_type.value
    smiles = snapshot.inputs.representative_smiles.value
    requires_structure = invention_type in STRUCTURE_REQUIRED_TYPES

    if smiles is None:
        if structure_assessment is not None:
            findings.append(
                blocking_finding(
                    case_id=snapshot.case_id,
                    snapshot_id=snapshot.snapshot_id,
                    rule_id="VAL-STRUCT-004",
                    field_path="/inputs/representative_smiles",
                    code="STRUCTURE_ASSESSMENT_MISMATCH",
                    message_key="structure_assessment_mismatch",
                )
            )
        elif requires_structure:
            findings.append(
                blocking_finding(
                    case_id=snapshot.case_id,
                    snapshot_id=snapshot.snapshot_id,
                    rule_id="VAL-STRUCT-001",
                    field_path="/inputs/representative_smiles",
                    code="STRUCTURE_REQUIRED",
                    message_key="structure_required",
                )
            )
    elif structure_assessment is None:
        findings.append(
            blocking_finding(
                case_id=snapshot.case_id,
                snapshot_id=snapshot.snapshot_id,
                rule_id="VAL-STRUCT-002",
                field_path="/inputs/representative_smiles",
                code="STRUCTURE_VALIDATION_REQUIRED",
                message_key="structure_validation_required",
            )
        )
    elif not assessment_is_current:
        findings.append(
            blocking_finding(
                case_id=snapshot.case_id,
                snapshot_id=snapshot.snapshot_id,
                rule_id="VAL-STRUCT-004",
                field_path="/inputs/representative_smiles",
                code="STRUCTURE_ASSESSMENT_MISMATCH",
                message_key="structure_assessment_mismatch",
            )
        )
    elif isinstance(structure_assessment, ValidStructureAssessment):
        if not verified_valid_assessment:
            findings.append(
                blocking_finding(
                    case_id=snapshot.case_id,
                    snapshot_id=snapshot.snapshot_id,
                    rule_id="VAL-STRUCT-004",
                    field_path="/inputs/representative_smiles",
                    code="STRUCTURE_ASSESSMENT_MISMATCH",
                    message_key="structure_assessment_mismatch",
                )
            )
    else:
        findings.append(
            blocking_finding(
                case_id=snapshot.case_id,
                snapshot_id=snapshot.snapshot_id,
                rule_id="VAL-STRUCT-003",
                field_path="/inputs/representative_smiles",
                code="STRUCTURE_INVALID",
                message_key="structure_invalid",
            )
        )

    findings.sort(key=lambda item: (item.rule_id, item.field_path, item.code))
    return GenerationReadiness(
        case_status=CaseStatus.DRAFT if findings else CaseStatus.READY,
        findings=tuple(findings),
    )


def can_transition_run(current: RunStatus, target: RunStatus) -> bool:
    return target in _RUN_TRANSITIONS[current]
