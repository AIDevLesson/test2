from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

import pytest
from patentpilot.adapters.chemistry import RdkitChemistryService
from patentpilot.domain import (
    CANONICALIZATION_SCHEME,
    MAX_DUPLICATE_ASSESSMENTS,
    STRUCTURE_POLICY_VERSION,
    InputFieldReference,
    InputSnapshot,
    InventionType,
    StructureIdentityConflictError,
    StructureIdentityScopeError,
    StructureInput,
    StructureSourceBindingError,
    UserInventionInput,
    ValidStructureAssessment,
    compute_canonical_sha256,
    compute_structure_key_sha256,
    detect_canonical_duplicates,
)

CASE_ID = UUID("00000000-0000-0000-0000-000000000451")
TOOL_VERSION = "2026.3.3"


def make_snapshot(*, smiles: str, snapshot_number: int, case_id: UUID = CASE_ID) -> InputSnapshot:
    return InputSnapshot.from_user_input(
        case_id=case_id,
        case_version=snapshot_number,
        snapshot_id=UUID(int=4_500 + snapshot_number),
        created_at=datetime(2099, 1, snapshot_number, tzinfo=UTC),
        user_input=UserInventionInput(
            invention_type=InventionType.NEW_COMPOUND,
            structure=StructureInput(smiles=smiles),
        ),
    )


def make_valid(
    *,
    raw_smiles: str,
    canonical_smiles: str,
    snapshot_number: int,
    case_id: UUID = CASE_ID,
    tool_version: str = TOOL_VERSION,
) -> ValidStructureAssessment:
    snapshot = make_snapshot(
        smiles=raw_smiles,
        snapshot_number=snapshot_number,
        case_id=case_id,
    )
    source_reference = snapshot.representative_smiles_reference()
    assert source_reference is not None
    return ValidStructureAssessment(
        case_id=case_id,
        snapshot_id=snapshot.snapshot_id,
        source_reference=source_reference,
        tool_version=tool_version,
        canonical_isomeric_smiles=canonical_smiles,
        canonical_sha256=compute_canonical_sha256(canonical_smiles),
        structure_key_sha256=compute_structure_key_sha256(
            canonicalization_scheme=CANONICALIZATION_SCHEME,
            policy_version=STRUCTURE_POLICY_VERSION,
            tool_version=tool_version,
            canonical_isomeric_smiles=canonical_smiles,
        ),
        atom_count=3,
        bond_count=2,
        component_count=1,
    )


def current_resolver(
    *assessments: ValidStructureAssessment,
) -> Callable[[ValidStructureAssessment], bool]:
    current = frozenset(assessments)
    return current.__contains__


def test_exact_canonical_aliases_group_deterministically_without_source_merging() -> None:
    first = make_valid(raw_smiles="CCO", canonical_smiles="CCO", snapshot_number=1)
    second = make_valid(raw_smiles="OCC", canonical_smiles="CCO", snapshot_number=2)

    resolver = current_resolver(first, second)
    forward = detect_canonical_duplicates((first, second), assessment_resolver=resolver)
    reverse = detect_canonical_duplicates((second, first), assessment_resolver=resolver)

    assert forward == reverse
    assert len(forward) == 1
    assert forward[0].structure_key_sha256 == first.structure_key_sha256
    assert forward[0].source_references == tuple(
        sorted(
            (first.source_reference, second.source_reference),
            key=lambda reference: (
                str(reference.case_id),
                str(reference.snapshot_id),
                reference.field_path,
                reference.value_sha256,
            ),
        )
    )
    assert first.source_reference.value_sha256 != second.source_reference.value_sha256


def test_distinct_canonical_stereoisomers_are_not_duplicates() -> None:
    first = make_valid(
        raw_smiles="F[C@H](Cl)Br",
        canonical_smiles="F[C@H](Cl)Br",
        snapshot_number=1,
    )
    second = make_valid(
        raw_smiles="F[C@@H](Cl)Br",
        canonical_smiles="F[C@@H](Cl)Br",
        snapshot_number=2,
    )

    assert (
        detect_canonical_duplicates(
            (first, second),
            assessment_resolver=current_resolver(first, second),
        )
        == ()
    )
    assert first.structure_key_sha256 != second.structure_key_sha256


def test_repeating_the_same_source_is_not_a_duplicate_group() -> None:
    assessment = make_valid(raw_smiles="CCO", canonical_smiles="CCO", snapshot_number=1)

    assert (
        detect_canonical_duplicates(
            (assessment, assessment),
            assessment_resolver=current_resolver(assessment),
        )
        == ()
    )


def test_mixed_case_or_tool_namespace_fails_closed() -> None:
    first = make_valid(raw_smiles="CCO", canonical_smiles="CCO", snapshot_number=1)
    other_case = make_valid(
        raw_smiles="OCC",
        canonical_smiles="CCO",
        snapshot_number=2,
        case_id=UUID("00000000-0000-0000-0000-000000000499"),
    )
    other_tool = make_valid(
        raw_smiles="OCC",
        canonical_smiles="CCO",
        snapshot_number=2,
        tool_version="2026.3.4",
    )

    with pytest.raises(StructureIdentityScopeError):
        detect_canonical_duplicates(
            (first, other_case),
            assessment_resolver=current_resolver(first, other_case),
        )
    with pytest.raises(StructureIdentityScopeError):
        detect_canonical_duplicates(
            (first, other_tool),
            assessment_resolver=current_resolver(first, other_tool),
        )


def test_tampered_structure_key_is_recomputed_and_rejected() -> None:
    valid = make_valid(raw_smiles="CCO", canonical_smiles="CCO", snapshot_number=1)
    payload = valid.model_dump(mode="python")
    payload["structure_key_sha256"] = "0" * 64
    tampered = ValidStructureAssessment.model_construct(**payload)

    with pytest.raises(StructureIdentityConflictError):
        detect_canonical_duplicates((tampered,), assessment_resolver=current_resolver(valid))


def test_duplicate_batch_limit_is_enforced_before_grouping() -> None:
    valid = make_valid(raw_smiles="CCO", canonical_smiles="CCO", snapshot_number=1)

    with pytest.raises(StructureIdentityScopeError):
        detect_canonical_duplicates(
            tuple(valid for _ in range(MAX_DUPLICATE_ASSESSMENTS + 1)),
            assessment_resolver=current_resolver(valid),
        )


def test_tampered_source_reference_is_rejected_before_duplicate_grouping() -> None:
    first = make_valid(raw_smiles="CCO", canonical_smiles="CCO", snapshot_number=1)
    second = make_valid(raw_smiles="OCC", canonical_smiles="CCO", snapshot_number=2)
    wrong_reference = InputFieldReference(
        case_id=first.case_id,
        snapshot_id=first.snapshot_id,
        field_path=first.source_reference.field_path,
        value_sha256="0" * 64,
    )
    tampered = ValidStructureAssessment.model_construct(
        **{**first.__dict__, "source_reference": wrong_reference}
    )

    with pytest.raises(StructureSourceBindingError):
        detect_canonical_duplicates(
            (tampered, second),
            assessment_resolver=current_resolver(first, second),
        )


def test_same_source_cannot_map_to_different_canonical_identities() -> None:
    first = make_valid(raw_smiles="CCO", canonical_smiles="CCO", snapshot_number=1)
    second_canonical = "CCN"
    conflicting = ValidStructureAssessment(
        **{
            **first.model_dump(mode="python"),
            "canonical_isomeric_smiles": second_canonical,
            "canonical_sha256": compute_canonical_sha256(second_canonical),
            "structure_key_sha256": compute_structure_key_sha256(
                canonicalization_scheme=CANONICALIZATION_SCHEME,
                policy_version=STRUCTURE_POLICY_VERSION,
                tool_version=TOOL_VERSION,
                canonical_isomeric_smiles=second_canonical,
            ),
        }
    )

    with pytest.raises(StructureIdentityConflictError):
        detect_canonical_duplicates(
            (first, conflicting),
            assessment_resolver=lambda _assessment: True,
        )


def test_same_source_locator_cannot_carry_different_value_hashes() -> None:
    first = make_valid(raw_smiles="CCO", canonical_smiles="CCO", snapshot_number=1)
    conflicting_reference = InputFieldReference(
        case_id=first.case_id,
        snapshot_id=first.snapshot_id,
        field_path=first.source_reference.field_path,
        value_sha256="0" * 64,
    )
    conflicting = ValidStructureAssessment(
        **{
            **first.model_dump(mode="python"),
            "source_reference": conflicting_reference,
        }
    )

    with pytest.raises(StructureIdentityConflictError):
        detect_canonical_duplicates(
            (first, conflicting),
            assessment_resolver=lambda _assessment: True,
        )


def test_duplicate_resolver_reassesses_source_before_accepting_identity() -> None:
    service = RdkitChemistryService()
    bad_snapshot = make_snapshot(smiles="C1CC", snapshot_number=3)
    good_snapshot = make_snapshot(smiles="CCO", snapshot_number=4)
    good = service.assess(good_snapshot)
    assert isinstance(good, ValidStructureAssessment)
    bad_reference = bad_snapshot.representative_smiles_reference()
    assert bad_reference is not None
    forged = ValidStructureAssessment(
        **{
            **good.model_dump(mode="python"),
            "snapshot_id": bad_snapshot.snapshot_id,
            "source_reference": bad_reference,
        }
    )
    snapshots = {
        bad_snapshot.snapshot_id: bad_snapshot,
        good_snapshot.snapshot_id: good_snapshot,
    }

    def reassess(candidate: ValidStructureAssessment) -> bool:
        snapshot = snapshots.get(candidate.snapshot_id)
        return snapshot is not None and service.assess(snapshot) == candidate

    with pytest.raises(StructureSourceBindingError):
        detect_canonical_duplicates((forged, good), assessment_resolver=reassess)
