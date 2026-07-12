from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from patentpilot.adapters.chemistry import RdkitChemistryService
from patentpilot.adapters.generation import (
    ConservativeClaimService,
    GroundedMockDraftProvider,
)
from patentpilot.domain import (
    ClaimKind,
    Disposition,
    DraftBundle,
    InputFieldReference,
    InputSnapshot,
    InventionType,
    Provenance,
    ProvenanceStatus,
    StructureInput,
    UserInventionInput,
    ValidStructureAssessment,
    VerifiedSourceReference,
    validate_anti_fabrication,
    validate_claim_support,
)
from patentpilot.ports.generation import DraftInputNotReadyError, UnsafeDraftError
from pydantic import ValidationError

CASE_ID = UUID("00000000-0000-0000-0000-000000000701")
SNAPSHOT_ID = UUID("00000000-0000-0000-0000-000000000702")
RUN_ID = UUID("00000000-0000-0000-0000-000000000703")


def snapshot(**changes: object) -> InputSnapshot:
    payload: dict[str, object] = {
        "invention_title": "합성 테스트 발명",
        "invention_type": InventionType.COMPOSITION,
        "technical_field": "합성 테스트 기술분야",
        "invention_idea": "합성 테스트 아이디어",
        "problem": "합성 테스트 과제",
        "solution": "합성 테스트 해결수단",
        "inventive_features": ("합성 특징 A", "합성 특징 B"),
    }
    payload.update(changes)
    return InputSnapshot.from_user_input(
        case_id=CASE_ID,
        case_version=1,
        snapshot_id=SNAPSHOT_ID,
        created_at=datetime(2099, 1, 1, tzinfo=UTC),
        user_input=UserInventionInput.model_validate(payload),
    )


def populate(source: InputSnapshot) -> DraftBundle:
    base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    return ConservativeClaimService().populate(source, base)


def test_conservative_independent_and_dependent_claims_are_fully_supported() -> None:
    source = snapshot()
    bundle = populate(source)

    assert [claim.number for claim in bundle.claims] == [1, 2, 3]
    assert bundle.claims[0].kind is ClaimKind.INDEPENDENT
    assert bundle.claims[0].limitations[0].text == "합성 테스트 해결수단"
    assert all(claim.parent_number == 1 for claim in bundle.claims[1:])
    assert [claim.limitations[0].text for claim in bundle.claims[1:]] == [
        "합성 특징 A",
        "합성 특징 B",
    ]
    assert all(
        claim.provenance.status is ProvenanceStatus.NEEDS_REVIEW
        and Disposition.USER_CONFIRMATION_REQUIRED in claim.dispositions
        for claim in bundle.claims
    )
    assert validate_claim_support(source, bundle) == ()
    assert validate_anti_fabrication(source, bundle) == ()


def test_every_limitation_terminates_at_its_exact_current_input() -> None:
    source = snapshot()
    bundle = populate(source)
    for claim in bundle.claims:
        for limitation in claim.limitations:
            assert limitation.provenance.status is ProvenanceStatus.USER_CONFIRMED
            assert limitation.support_references == limitation.provenance.source_references
            for reference in limitation.support_references:
                assert isinstance(reference, InputFieldReference)
                assert source.reference_is_current(reference)
                assert source.value_for_reference(reference) == limitation.text


def test_claim_population_is_deterministic_for_the_same_immutable_scope() -> None:
    source = snapshot()
    base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    service = ConservativeClaimService()
    first = service.populate(source, base)
    second = service.populate(source, base)
    assert first == second
    assert first.model_dump_json() == second.model_dump_json()


def test_multiclause_user_limitations_keep_exact_source_grounding() -> None:
    source = snapshot(
        solution="첫 해결수단. 두 번째 해결수단. 세 번째 해결수단",
        inventive_features=("특징 A. 특징 B",),
    )
    bundle = populate(source)
    assert validate_claim_support(source, bundle) == ()
    assert validate_anti_fabrication(source, bundle) == ()
    assert {assertion.text for assertion in bundle.blocks[-1].assertions} == {
        "첫 해결수단",
        "두 번째 해결수단",
        "세 번째 해결수단",
        "특징 A",
        "특징 B",
    }


def test_semicolon_source_fragments_fail_closed_instead_of_mosaic_support() -> None:
    source = snapshot(solution="첫 해결수단; 두 번째 해결수단")
    base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    with pytest.raises(UnsafeDraftError, match="failed grounded-output"):
        ConservativeClaimService().populate(source, base)


def test_stale_terminal_reference_is_a_blocker() -> None:
    source = snapshot()
    bundle = populate(source)
    payload = bundle.model_dump(mode="python")
    limitation = payload["claims"][0]["limitations"][0]
    stale = InputFieldReference(
        case_id=source.case_id,
        snapshot_id=source.snapshot_id,
        field_path="/solution",
        value_sha256="0" * 64,
    )
    limitation["support_references"] = (stale,)
    limitation["provenance"] = Provenance(
        status=ProvenanceStatus.USER_CONFIRMED,
        source_references=(stale,),
    ).model_dump(mode="python")
    tampered = DraftBundle.model_validate(payload)
    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_TERMINAL_SUPPORT_INVALID"
    }


def test_bundle_from_another_snapshot_scope_is_a_blocker() -> None:
    source = snapshot()
    bundle = populate(source)
    other = InputSnapshot.from_user_input(
        case_id=UUID("00000000-0000-0000-0000-000000000799"),
        case_version=1,
        user_input=UserInventionInput(
            invention_type=InventionType.COMPOSITION,
            technical_field="다른 기술분야",
            invention_idea="다른 아이디어",
            problem="다른 과제",
            solution="다른 해결수단",
            inventive_features=("다른 특징",),
        ),
    )
    assert {finding.code for finding in validate_claim_support(other, bundle)} == {
        "CLAIM_SCOPE_MISMATCH"
    }


def test_unresolved_verified_source_is_not_terminal_support() -> None:
    source = snapshot()
    bundle = populate(source)
    payload = bundle.model_dump(mode="python")
    verified = VerifiedSourceReference(
        case_id=source.case_id,
        source_record_id=UUID("00000000-0000-0000-0000-000000000798"),
        locator_sha256="1" * 64,
    )
    limitation = payload["claims"][0]["limitations"][0]
    limitation["support_references"] = (verified,)
    limitation["provenance"] = Provenance(
        status=ProvenanceStatus.SOURCE_GROUNDED,
        source_references=(verified,),
    ).model_dump(mode="python")
    tampered = DraftBundle.model_validate(payload)
    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_TERMINAL_SUPPORT_INVALID"
    }


def test_model_suggested_only_limitation_is_a_blocker() -> None:
    source = snapshot()
    bundle = populate(source)
    payload = bundle.model_dump(mode="python")
    limitation = payload["claims"][0]["limitations"][0]
    limitation["support_references"] = ()
    limitation["provenance"] = Provenance(status=ProvenanceStatus.MODEL_SUGGESTED).model_dump(
        mode="python"
    )
    tampered = DraftBundle.model_validate(payload)
    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_TERMINAL_SUPPORT_INVALID"
    }


def test_missing_parent_and_noncanonical_sequence_are_blocked() -> None:
    source = snapshot()
    bundle = populate(source)
    payload = bundle.model_dump(mode="python")
    payload["claims"] = tuple(payload["claims"][1:])
    payload["blocks"][-1]["content"] = "\n".join(claim["text"] for claim in payload["claims"])
    payload["blocks"][-1]["assertions"] = tuple(payload["blocks"][-1]["assertions"][1:])
    payload["blocks"][-1]["provenance"]["source_references"] = tuple(
        reference
        for claim in payload["claims"]
        for limitation in claim["limitations"]
        for reference in limitation["support_references"]
    )
    tampered = DraftBundle.model_validate(payload)
    codes = {finding.code for finding in validate_claim_support(source, tampered)}
    assert codes == {"CLAIM_NUMBER_SEQUENCE_INVALID", "CLAIM_PARENT_INVALID"}


def test_parent_cycle_is_rejected_by_the_claim_schema_before_graph_validation() -> None:
    bundle = populate(snapshot())
    payload = bundle.claims[1].model_dump(mode="python")
    payload["parent_number"] = payload["number"]
    with pytest.raises(ValidationError, match="earlier claim"):
        type(bundle.claims[1]).model_validate(payload)


def test_missing_review_disposition_is_a_blocker() -> None:
    source = snapshot()
    bundle = populate(source)
    payload = bundle.model_dump(mode="python")
    payload["claims"][0]["dispositions"] = ()
    tampered = DraftBundle.model_validate(payload)
    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_REVIEW_STATE_INVALID"
    }


def test_feature_overflow_fails_without_truncation() -> None:
    source = snapshot(inventive_features=tuple(f"합성 특징 {index}" for index in range(30)))
    base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    with pytest.raises(DraftInputNotReadyError, match="not ready"):
        ConservativeClaimService().populate(source, base)


def test_exact_maximum_claim_count_is_supported_without_truncation() -> None:
    features = tuple(f"합성 특징 {index}" for index in range(29))
    source = snapshot(inventive_features=features)
    bundle = populate(source)
    assert len(bundle.claims) == 30
    assert tuple(claim.limitations[0].text for claim in bundle.claims[1:]) == features


def test_user_structure_is_linked_only_after_trusted_current_reassessment() -> None:
    source = snapshot(
        invention_type=InventionType.NEW_COMPOUND,
        structure=StructureInput(smiles="CCO"),
    )
    base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    with pytest.raises(DraftInputNotReadyError, match="not ready"):
        ConservativeClaimService().populate(source, base)

    result = RdkitChemistryService().assess(source)
    assert isinstance(result, ValidStructureAssessment)
    bundle = ConservativeClaimService().populate(
        source,
        base,
        structure_assessment=result,
        structure_assessment_resolver=lambda _snapshot: result,
    )
    structure_limitations = [
        limitation
        for claim in bundle.claims
        for limitation in claim.limitations
        if limitation.text == "CCO"
    ]
    assert len(structure_limitations) == 1
    assert isinstance(structure_limitations[0].support_references[0], InputFieldReference)
    assert structure_limitations[0].support_references[0].field_path == "/representative_smiles"
    assert validate_claim_support(source, bundle) == ()
