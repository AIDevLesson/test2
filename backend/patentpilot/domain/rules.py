"""Deterministic readiness and state rules approved by DEC-024."""

from __future__ import annotations

from collections.abc import Callable

from pydantic import Field

from patentpilot.domain.anti_fabrication import (
    contains_completed_result_language,
    contains_uncertain_source_language,
    grounded_assertion_kinds,
    grounded_source_assertion_count,
    patent_identifier_occurrences,
    split_grounded_clauses,
)
from patentpilot.domain.base import (
    MAX_ASSERTIONS_PER_BLOCK,
    MAX_INVENTIVE_FEATURES_FOR_CLAIM_DRAFT,
    DomainModel,
)
from patentpilot.domain.drafts import CLAIM_STRUCTURE_LIMITATION_TYPES
from patentpilot.domain.enums import (
    CaseStatus,
    InventionType,
    PerformanceMetric,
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


def _capacity_finding(snapshot: InputSnapshot, field_name: str) -> ValidationFinding:
    return blocking_finding(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        rule_id="VAL-INPUT-003",
        field_path=f"/inputs/{field_name}",
        code="GENERATION_CAPACITY_EXCEEDED",
        message_key="generation_capacity_exceeded",
    )


def _grounded_clause_assertion_count(text: str) -> int:
    return sum(len(grounded_assertion_kinds(clause)) for clause in split_grounded_clauses(text))


def _first_overflow_field(
    components: tuple[tuple[str, int], ...],
    *,
    initial_count: int = 0,
) -> str | None:
    count = initial_count
    for field_name, contribution in components:
        count += contribution
        if count > MAX_ASSERTIONS_PER_BLOCK:
            return field_name
    return None


def _append_unique_capacity_finding(
    snapshot: InputSnapshot,
    findings: list[ValidationFinding],
    field_name: str | None,
) -> None:
    if field_name is None:
        return
    field_path = f"/inputs/{field_name}"
    if any(
        finding.code == "GENERATION_CAPACITY_EXCEEDED" and finding.field_path == field_path
        for finding in findings
    ):
        return
    findings.append(_capacity_finding(snapshot, field_name))


def _performance_assertion_count(snapshot: InputSnapshot) -> int:
    data = snapshot.inputs.performance_data.value or ()
    used: set[int] = set()
    count = 0
    for index, datum in enumerate(data):
        if index in used:
            continue
        if datum.metric in {
            PerformanceMetric.COLOR_COORDINATE_X,
            PerformanceMetric.COLOR_COORDINATE_Y,
        }:
            counterpart_metric = (
                PerformanceMetric.COLOR_COORDINATE_Y
                if datum.metric is PerformanceMetric.COLOR_COORDINATE_X
                else PerformanceMetric.COLOR_COORDINATE_X
            )
            match_index = next(
                (
                    candidate_index
                    for candidate_index, candidate in enumerate(data)
                    if candidate_index not in used
                    and candidate_index != index
                    and candidate.metric is counterpart_metric
                    and candidate.sample_label == datum.sample_label
                    and candidate.measurement_conditions == datum.measurement_conditions
                ),
                None,
            )
            if match_index is not None:
                used.add(match_index)
        used.add(index)
        count += 1
    return count


def _append_generation_input_findings(
    snapshot: InputSnapshot,
    findings: list[ValidationFinding],
) -> None:
    values = snapshot.inputs
    features = values.inventive_features.value or ()
    if len(features) > MAX_INVENTIVE_FEATURES_FOR_CLAIM_DRAFT:
        _append_unique_capacity_finding(snapshot, findings, "inventive_features")

    section_budgets: tuple[tuple[str, int], ...] = (
        (
            "invention_title",
            len(patent_identifier_occurrences(values.invention_title.value or "")),
        ),
        (
            "technical_field",
            1 + grounded_source_assertion_count(values.technical_field.value or ""),
        ),
        (
            "background",
            (
                1 + grounded_source_assertion_count(values.background.value)
                if values.background.value is not None
                else 0
            ),
        ),
        (
            "problem",
            1 + grounded_source_assertion_count(values.problem.value or ""),
        ),
    )
    for field_name, count in section_budgets:
        if count > MAX_ASSERTIONS_PER_BLOCK:
            _append_unique_capacity_finding(snapshot, findings, field_name)

    solution_components = (
        (
            "invention_idea",
            (
                1 + grounded_source_assertion_count(values.invention_idea.value)
                if values.invention_idea.value is not None
                else 1
            ),
        ),
        (
            "solution",
            (
                1 + grounded_source_assertion_count(values.solution.value)
                if values.solution.value is not None
                else 1
            ),
        ),
        (
            "inventive_features",
            1 + sum(grounded_source_assertion_count(feature) for feature in features),
        ),
        (
            "representative_smiles",
            (
                1 + grounded_source_assertion_count(values.representative_smiles.value)
                if values.representative_smiles.value
                else 0
            ),
        ),
    )
    _append_unique_capacity_finding(
        snapshot,
        findings,
        _first_overflow_field(solution_components),
    )
    claim_structure = (
        values.representative_smiles.value
        if values.invention_type.value in CLAIM_STRUCTURE_LIMITATION_TYPES
        else None
    )
    claim_components = (
        (
            "solution",
            (
                _grounded_clause_assertion_count(values.solution.value)
                if values.solution.value is not None
                else 0
            ),
        ),
        (
            "inventive_features",
            sum(_grounded_clause_assertion_count(feature) for feature in features),
        ),
        (
            "representative_smiles",
            (_grounded_clause_assertion_count(claim_structure) if claim_structure else 0),
        ),
    )
    _append_unique_capacity_finding(
        snapshot,
        findings,
        _first_overflow_field(claim_components, initial_count=1),
    )

    performance_count = _performance_assertion_count(snapshot)
    expected = values.expected_effects.value
    effects_components = (
        (
            "expected_effects",
            1 + grounded_source_assertion_count(expected) if expected is not None else 0,
        ),
        ("performance_data", 1 + performance_count if performance_count else 0),
    )
    _append_unique_capacity_finding(
        snapshot,
        findings,
        _first_overflow_field(effects_components),
    )
    synthesis = values.synthesis_route.value
    examples_components = (
        (
            "synthesis_route",
            1 + grounded_source_assertion_count(synthesis) if synthesis is not None else 0,
        ),
        ("performance_data", 1 + performance_count if performance_count else 0),
    )
    _append_unique_capacity_finding(
        snapshot,
        findings,
        _first_overflow_field(examples_components),
    )

    if synthesis is not None and contains_uncertain_source_language(synthesis):
        findings.append(
            blocking_finding(
                case_id=snapshot.case_id,
                snapshot_id=snapshot.snapshot_id,
                rule_id="VAL-INPUT-004",
                field_path="/inputs/synthesis_route",
                code="UNCERTAIN_PROCEDURE_NOT_ALLOWED",
                message_key="uncertain_procedure_not_allowed",
            )
        )
    if expected is not None and contains_completed_result_language(expected):
        findings.append(
            blocking_finding(
                case_id=snapshot.case_id,
                snapshot_id=snapshot.snapshot_id,
                rule_id="VAL-INPUT-005",
                field_path="/inputs/expected_effects",
                code="COMPLETED_RESULT_IN_EXPECTED_EFFECT",
                message_key="completed_result_in_expected_effect",
            )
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

    _append_generation_input_findings(snapshot, findings)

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
