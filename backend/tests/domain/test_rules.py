from __future__ import annotations

from collections.abc import Callable

import pytest
from patentpilot.domain import (
    CANONICALIZATION_SCHEME,
    STRUCTURE_POLICY_VERSION,
    CaseStatus,
    Disposition,
    FindingSeverity,
    InputSnapshot,
    InventionType,
    NonValidStructureAssessment,
    RunStatus,
    StructureAssessmentOutcome,
    StructureAssessmentResult,
    StructureFailureCode,
    StructureInput,
    StructureValidationStatus,
    ValidationFinding,
    ValidStructureAssessment,
    can_transition_run,
    compute_canonical_sha256,
    compute_structure_key_sha256,
    validate_generation_readiness,
)
from pydantic import ValidationError


def make_assessment(
    snapshot: InputSnapshot,
    status: StructureValidationStatus,
) -> StructureAssessmentResult:
    smiles = snapshot.inputs.representative_smiles.value
    source_reference = snapshot.representative_smiles_reference()
    assert smiles is not None and source_reference is not None
    if status is StructureValidationStatus.VALID:
        return ValidStructureAssessment(
            case_id=snapshot.case_id,
            snapshot_id=snapshot.snapshot_id,
            source_reference=source_reference,
            tool_version="synthetic-rules-test-v1",
            canonical_isomeric_smiles=smiles,
            canonical_sha256=compute_canonical_sha256(smiles),
            structure_key_sha256=compute_structure_key_sha256(
                canonicalization_scheme=CANONICALIZATION_SCHEME,
                policy_version=STRUCTURE_POLICY_VERSION,
                tool_version="synthetic-rules-test-v1",
                canonical_isomeric_smiles=smiles,
            ),
            atom_count=1,
            bond_count=0,
            component_count=1,
        )
    if status is StructureValidationStatus.AMBIGUOUS:
        return NonValidStructureAssessment(
            case_id=snapshot.case_id,
            snapshot_id=snapshot.snapshot_id,
            source_reference=source_reference,
            outcome=StructureAssessmentOutcome.AMBIGUOUS,
            code=StructureFailureCode.STEREOCHEMISTRY_UNSPECIFIED,
        )
    return NonValidStructureAssessment(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        source_reference=source_reference,
        outcome=StructureAssessmentOutcome.INVALID,
        code=StructureFailureCode.SMILES_PARSE_FAILED,
    )


def test_ready_composition_does_not_require_optional_fields_or_structure(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory(
        background=None,
        synthesis_route=None,
        expected_effects=None,
        performance_data=(),
        structure=None,
    )

    readiness = validate_generation_readiness(snapshot)

    assert readiness.case_status is CaseStatus.READY
    assert readiness.can_generate is True
    assert readiness.findings == ()


@pytest.mark.parametrize(
    "invention_type",
    [InventionType.NEW_COMPOUND, InventionType.SUBSTITUENT_SCOPE],
)
def test_structure_required_invention_types_block_without_structure(
    snapshot_factory: Callable[..., InputSnapshot],
    invention_type: InventionType,
) -> None:
    snapshot = snapshot_factory(invention_type=invention_type, structure=None)

    readiness = validate_generation_readiness(snapshot)

    assert readiness.case_status is CaseStatus.DRAFT
    assert "STRUCTURE_REQUIRED" in {finding.code for finding in readiness.findings}


def test_user_structure_requires_trusted_validation_before_generation(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory(
        invention_type=InventionType.NEW_COMPOUND,
        structure=StructureInput(smiles="C"),
    )

    pending = validate_generation_readiness(snapshot)
    assessment = make_assessment(snapshot, StructureValidationStatus.VALID)
    valid = validate_generation_readiness(
        snapshot,
        assessment,
        structure_assessment_resolver=lambda _snapshot: assessment,
    )

    assert {finding.code for finding in pending.findings} == {"STRUCTURE_VALIDATION_REQUIRED"}
    assert valid.can_generate is True


@pytest.mark.parametrize(
    "status",
    [StructureValidationStatus.INVALID, StructureValidationStatus.AMBIGUOUS],
)
def test_invalid_provided_structure_blocks_every_invention_type(
    snapshot_factory: Callable[..., InputSnapshot],
    status: StructureValidationStatus,
) -> None:
    snapshot = snapshot_factory(
        invention_type=InventionType.PERFORMANCE_IMPROVEMENT,
        structure=StructureInput(smiles="C"),
    )

    readiness = validate_generation_readiness(snapshot, make_assessment(snapshot, status))

    assert {finding.code for finding in readiness.findings} == {"STRUCTURE_INVALID"}


def test_stale_structure_assessment_cannot_unlock_generation(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    source = snapshot_factory(
        invention_type=InventionType.NEW_COMPOUND,
        structure=StructureInput(smiles="C"),
    )
    stale = make_assessment(source, StructureValidationStatus.VALID)
    snapshot = snapshot_factory(
        invention_type=InventionType.NEW_COMPOUND,
        structure=StructureInput(smiles="N"),
    )

    readiness = validate_generation_readiness(snapshot, stale)

    assert {finding.code for finding in readiness.findings} == {"STRUCTURE_ASSESSMENT_MISMATCH"}


def test_assessment_without_user_structure_is_rejected_by_readiness(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    source = snapshot_factory(structure=StructureInput(smiles="C"))
    assessment = make_assessment(source, StructureValidationStatus.VALID)
    snapshot = snapshot_factory(structure=None)

    readiness = validate_generation_readiness(snapshot, assessment)

    assert {finding.code for finding in readiness.findings} == {"STRUCTURE_ASSESSMENT_MISMATCH"}


def test_missing_input_findings_do_not_echo_confidential_values(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    sentinel = "SYNTHETIC-CONFIDENTIAL-SENTINEL"
    snapshot = snapshot_factory(solution=None, background=sentinel)

    readiness = validate_generation_readiness(snapshot)

    assert readiness.findings
    assert all(sentinel not in finding.safe_message for finding in readiness.findings)


def test_finding_rejects_dynamic_message_and_inconsistent_blocking_severity(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory()
    common = {
        "case_id": snapshot.case_id,
        "snapshot_id": snapshot.snapshot_id,
        "rule_id": "TEST-001",
        "field_path": "/inputs/solution",
        "code": "SYNTHETIC_TEST_CODE",
    }

    with pytest.raises(ValidationError):
        ValidationFinding.model_validate(
            {
                **common,
                "severity": FindingSeverity.HIGH,
                "safe_message": "SYNTHETIC-CONFIDENTIAL-SENTINEL",
                "dispositions": (Disposition.GENERATION_BLOCKED,),
            }
        )
    with pytest.raises(ValidationError):
        ValidationFinding.model_validate(
            {
                **common,
                "severity": FindingSeverity.HIGH,
                "safe_message": "초안 생성에 필요한 입력이 누락되었습니다.",
                "dispositions": (),
            }
        )


@pytest.mark.parametrize(
    ("current", "target", "expected"),
    [
        (RunStatus.PENDING, RunStatus.GENERATED, True),
        (RunStatus.GENERATED, RunStatus.VALIDATED, True),
        (RunStatus.VALIDATED, RunStatus.EXPORTED, True),
        (RunStatus.VALIDATED, RunStatus.EXPORT_FAILED, True),
        (RunStatus.EXPORT_FAILED, RunStatus.EXPORTED, True),
        (RunStatus.EXPORTED, RunStatus.GENERATED, False),
        (RunStatus.VALIDATION_FAILED, RunStatus.VALIDATED, False),
        (RunStatus.PENDING, RunStatus.EXPORTED, False),
    ],
)
def test_run_transition_contract(
    current: RunStatus,
    target: RunStatus,
    expected: bool,
) -> None:
    assert can_transition_run(current, target) is expected
