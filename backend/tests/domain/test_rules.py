from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal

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
    PerformanceMetric,
    RunStatus,
    StructureAssessmentOutcome,
    StructureAssessmentResult,
    StructureFailureCode,
    StructureInput,
    StructureValidationStatus,
    UserPerformanceDatum,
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


def test_twenty_nine_features_remain_generation_ready(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory(
        inventive_features=tuple(f"합성 특징 {index}" for index in range(29))
    )

    assert validate_generation_readiness(snapshot).can_generate is True


@pytest.mark.parametrize("feature_count", [30, 46, 100])
def test_claim_feature_capacity_is_a_field_level_readiness_blocker(
    snapshot_factory: Callable[..., InputSnapshot],
    feature_count: int,
) -> None:
    snapshot = snapshot_factory(
        inventive_features=tuple(f"합성 특징 {index}" for index in range(feature_count))
    )

    readiness = validate_generation_readiness(snapshot)

    assert readiness.can_generate is False
    finding = next(
        item for item in readiness.findings if item.code == "GENERATION_CAPACITY_EXCEEDED"
    )
    assert finding.field_path == "/inputs/inventive_features"
    assert finding.dispositions == (Disposition.GENERATION_BLOCKED,)


def test_multi_clause_feature_assertion_capacity_is_blocked_before_generation(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    feature = "\n".join(f"구성 {index}" for index in range(51))
    snapshot = snapshot_factory(inventive_features=(feature,))

    readiness = validate_generation_readiness(snapshot)

    assert readiness.can_generate is False
    assert any(
        finding.code == "GENERATION_CAPACITY_EXCEEDED"
        and finding.field_path == "/inputs/inventive_features"
        for finding in readiness.findings
    )


@pytest.mark.parametrize(
    ("field_name", "line"),
    [
        ("invention_idea", "발명 아이디어 구성"),
        ("solution", "해결 구성요소"),
        ("expected_effects", "예상 정성 효과"),
        ("synthesis_route", "화합물 A를 합성하였다"),
    ],
)
def test_assertion_capacity_points_to_the_actual_overflow_field(
    snapshot_factory: Callable[..., InputSnapshot],
    field_name: str,
    line: str,
) -> None:
    value = "\n".join(f"{line} {index}" for index in range(51))
    snapshot = snapshot_factory(**{field_name: value})

    readiness = validate_generation_readiness(snapshot)

    assert any(
        finding.code == "GENERATION_CAPACITY_EXCEEDED"
        and finding.field_path == f"/inputs/{field_name}"
        for finding in readiness.findings
    )


@pytest.mark.parametrize("field_name", ["technical_field", "background", "problem"])
@pytest.mark.parametrize(("clause_count", "expected_ready"), [(49, True), (50, False)])
def test_single_section_assertion_capacity_boundary(
    snapshot_factory: Callable[..., InputSnapshot],
    field_name: str,
    clause_count: int,
    expected_ready: bool,
) -> None:
    value = "\n".join(f"{field_name} 근거 문장 {index}" for index in range(clause_count))
    snapshot = snapshot_factory(**{field_name: value})

    readiness = validate_generation_readiness(snapshot)
    matching = tuple(
        finding
        for finding in readiness.findings
        if finding.code == "GENERATION_CAPACITY_EXCEEDED"
        and finding.field_path == f"/inputs/{field_name}"
    )

    assert readiness.can_generate is expected_ready
    if expected_ready:
        assert matching == ()
    else:
        assert len(matching) == 1
        assert matching[0].severity is FindingSeverity.HIGH
        assert matching[0].dispositions == (Disposition.GENERATION_BLOCKED,)


@pytest.mark.parametrize(("datum_count", "expected_ready"), [(49, True), (50, False)])
def test_performance_assertion_capacity_boundary(
    snapshot_factory: Callable[..., InputSnapshot],
    datum_count: int,
    expected_ready: bool,
) -> None:
    performance_data = tuple(
        UserPerformanceDatum(
            metric=PerformanceMetric.EFFICIENCY,
            value=Decimal(index + 1),
            unit="%",
            sample_label=f"시료 {index}",
        )
        for index in range(datum_count)
    )
    snapshot = snapshot_factory(performance_data=performance_data)

    readiness = validate_generation_readiness(snapshot)
    matching = tuple(
        finding
        for finding in readiness.findings
        if finding.code == "GENERATION_CAPACITY_EXCEEDED"
        and finding.field_path == "/inputs/performance_data"
    )

    assert readiness.can_generate is expected_ready
    if expected_ready:
        assert matching == ()
    else:
        assert len(matching) == 1
        assert matching[0].severity is FindingSeverity.HIGH
        assert matching[0].dispositions == (Disposition.GENERATION_BLOCKED,)


def test_fifty_cie_pairs_exceed_the_performance_assertion_capacity(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    performance_data = tuple(
        datum
        for index in range(50)
        for datum in (
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.20"),
                unit="coordinate",
                sample_label=f"시료 {index}",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.35"),
                unit="coordinate",
                sample_label=f"시료 {index}",
            ),
        )
    )
    snapshot = snapshot_factory(performance_data=performance_data)

    readiness = validate_generation_readiness(snapshot)
    matching = tuple(
        finding
        for finding in readiness.findings
        if finding.code == "GENERATION_CAPACITY_EXCEEDED"
        and finding.field_path == "/inputs/performance_data"
    )

    assert readiness.can_generate is False
    assert len(matching) == 1
    assert matching[0].severity is FindingSeverity.HIGH
    assert matching[0].dispositions == (Disposition.GENERATION_BLOCKED,)


@pytest.mark.parametrize(
    ("field_name", "value", "code"),
    [
        ("synthesis_route", "화합물 A를 합성할 것이다", "UNCERTAIN_PROCEDURE_NOT_ALLOWED"),
        (
            "expected_effects",
            "The experiment confirmed higher efficiency",
            "COMPLETED_RESULT_IN_EXPECTED_EFFECT",
        ),
    ],
)
def test_semantically_misplaced_input_is_a_visible_readiness_blocker(
    snapshot_factory: Callable[..., InputSnapshot],
    field_name: str,
    value: str,
    code: str,
) -> None:
    snapshot = snapshot_factory(**{field_name: value})

    readiness = validate_generation_readiness(snapshot)

    assert readiness.can_generate is False
    assert code in {finding.code for finding in readiness.findings}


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
    "invention_type",
    [InventionType.COMPOSITION, InventionType.PERFORMANCE_IMPROVEMENT],
)
def test_optional_structure_is_ready_after_trusted_validation(
    snapshot_factory: Callable[..., InputSnapshot],
    invention_type: InventionType,
) -> None:
    snapshot = snapshot_factory(
        invention_type=invention_type,
        structure=StructureInput(smiles="C"),
    )
    assessment = make_assessment(snapshot, StructureValidationStatus.VALID)

    pending = validate_generation_readiness(snapshot)

    readiness = validate_generation_readiness(
        snapshot,
        assessment,
        structure_assessment_resolver=lambda _snapshot: assessment,
    )

    assert {finding.code for finding in pending.findings} == {"STRUCTURE_VALIDATION_REQUIRED"}
    assert readiness.can_generate is True
    assert readiness.case_status is CaseStatus.READY
    assert readiness.findings == ()


@pytest.mark.parametrize(
    "status",
    [StructureValidationStatus.INVALID, StructureValidationStatus.AMBIGUOUS],
)
@pytest.mark.parametrize(
    "invention_type",
    [InventionType.COMPOSITION, InventionType.PERFORMANCE_IMPROVEMENT],
)
def test_invalid_optional_structure_blocks_both_optional_invention_types(
    snapshot_factory: Callable[..., InputSnapshot],
    status: StructureValidationStatus,
    invention_type: InventionType,
) -> None:
    snapshot = snapshot_factory(
        invention_type=invention_type,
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
