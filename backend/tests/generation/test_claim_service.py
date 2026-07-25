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
    AssertionKind,
    ClaimKind,
    ClaimLimitation,
    Disposition,
    DraftBundle,
    DraftSection,
    InputFieldReference,
    InputSnapshot,
    InventionType,
    Provenance,
    ProvenanceStatus,
    StructureInput,
    TechnicalAssertion,
    TemplateFragmentId,
    UserInventionInput,
    ValidStructureAssessment,
    VerifiedSourceReference,
    grounded_assertion_kinds,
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


def sync_aggregate_provenance(payload: dict[str, object]) -> None:
    claims = payload["claims"]
    assert isinstance(claims, (list, tuple))
    block_references: list[object] = []
    for claim in claims:
        assert isinstance(claim, dict)
        claim_references = tuple(
            reference
            for limitation in claim["limitations"]
            for reference in limitation["support_references"]
        )
        claim["provenance"]["source_references"] = claim_references
        block_references.extend(claim_references)
    blocks = payload["blocks"]
    assert isinstance(blocks, (list, tuple))
    blocks[-1]["provenance"]["source_references"] = tuple(block_references)


def populated_structure_bundle(source: InputSnapshot) -> DraftBundle:
    base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    result = RdkitChemistryService().assess(source)
    assert isinstance(result, ValidStructureAssessment)
    return ConservativeClaimService().populate(
        source,
        base,
        structure_assessment=result,
        structure_assessment_resolver=lambda _snapshot: result,
    )


def structure_limitation(source: InputSnapshot, *, identifier: int) -> ClaimLimitation:
    reference = source.representative_smiles_reference()
    assert isinstance(reference, InputFieldReference)
    provenance = Provenance(
        status=ProvenanceStatus.USER_CONFIRMED,
        source_references=(reference,),
    )
    return ClaimLimitation(
        limitation_id=UUID(int=identifier),
        text="CCO",
        provenance=provenance,
        support_references=(reference,),
        dispositions=(Disposition.USER_CONFIRMATION_REQUIRED,),
    )


def append_structure_claim_assertions(
    payload: dict[str, object], source: InputSnapshot, *, identifier: int
) -> None:
    reference = source.representative_smiles_reference()
    assert isinstance(reference, InputFieldReference)
    provenance = Provenance(
        status=ProvenanceStatus.USER_CONFIRMED,
        source_references=(reference,),
    )
    blocks = payload["blocks"]
    assert isinstance(blocks, (list, tuple))
    claim_block = blocks[-1]
    assert isinstance(claim_block, dict)
    claim_block["assertions"] = (
        *claim_block["assertions"],
        *(
            TechnicalAssertion(
                assertion_id=UUID(int=identifier + index),
                kind=kind,
                text="CCO",
                provenance=provenance,
            ).model_dump(mode="python")
            for index, kind in enumerate(grounded_assertion_kinds("CCO"))
        ),
    )


def test_conservative_independent_and_dependent_claims_are_fully_supported() -> None:
    source = snapshot()
    bundle = populate(source)

    assert [claim.number for claim in bundle.claims] == [1, 2, 3]
    assert bundle.claims[0].kind is ClaimKind.INDEPENDENT
    assert bundle.claims[0].limitations[0].text == "합성 테스트 해결수단"
    assert bundle.claims[0].text == (
        "독립항 근거 골격(법률 문장화 전) — 발명 유형: 조성물\n합성 테스트 해결수단"
    )
    assert bundle.blocks[-1].content == "\n\n".join(claim.text for claim in bundle.claims)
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
    assert {
        assertion.text
        for assertion in bundle.blocks[-1].assertions
        if assertion.kind is not AssertionKind.FORMATTING
    } == {
        "첫 해결수단",
        "두 번째 해결수단",
        "세 번째 해결수단",
        "특징 A",
        "특징 B",
    }
    formatting = tuple(
        assertion
        for assertion in bundle.blocks[-1].assertions
        if assertion.kind is AssertionKind.FORMATTING
    )
    assert len(formatting) == 1
    assert formatting[0].text == "독립항 근거 골격(법률 문장화 전) — 발명 유형: 조성물"
    assert formatting[0].template_fragment_id is TemplateFragmentId.CLAIM_COMPOSITION_SKELETON_LABEL
    assert formatting[0].provenance.status is ProvenanceStatus.MODEL_SUGGESTED


def test_semicolon_source_fragments_fail_closed_instead_of_mosaic_support() -> None:
    source = snapshot(solution="첫 해결수단; 두 번째 해결수단")
    with pytest.raises(UnsafeDraftError, match="failed grounded-output"):
        base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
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
    sync_aggregate_provenance(payload)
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
        "CLAIM_BLOCK_PROVENANCE_MISMATCH",
        "CLAIM_PROVENANCE_MISMATCH",
        "CLAIM_TERMINAL_SUPPORT_INVALID",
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
    sync_aggregate_provenance(payload)
    tampered = DraftBundle.model_validate(payload)
    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_TERMINAL_SUPPORT_INVALID"
    }


def test_missing_parent_and_noncanonical_sequence_are_blocked() -> None:
    source = snapshot()
    bundle = populate(source)
    payload = bundle.model_dump(mode="python")
    payload["claims"] = tuple(payload["claims"][1:])
    payload["blocks"][-1]["content"] = "\n\n".join(claim["text"] for claim in payload["claims"])
    payload["blocks"][-1]["assertions"] = tuple(
        assertion
        for assertion in payload["blocks"][-1]["assertions"]
        if assertion["text"] in payload["blocks"][-1]["content"]
    )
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


@pytest.mark.parametrize(
    "invention_type",
    [InventionType.NEW_COMPOUND, InventionType.SUBSTITUENT_SCOPE],
)
def test_required_user_structure_is_an_independent_limitation_after_trusted_reassessment(
    invention_type: InventionType,
) -> None:
    source = snapshot(
        invention_type=invention_type,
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
    assert structure_limitations[0] in bundle.claims[0].limitations
    assert all(
        limitation.text != "CCO" for claim in bundle.claims[1:] for limitation in claim.limitations
    )
    assert isinstance(structure_limitations[0].support_references[0], InputFieldReference)
    assert structure_limitations[0].support_references[0].field_path == "/representative_smiles"
    assert validate_claim_support(source, bundle) == ()


def test_claim_text_cannot_contain_content_outside_exact_composition() -> None:
    source = snapshot()
    bundle = populate(source)
    payload = bundle.model_dump(mode="python")
    payload["claims"][0]["text"] += "\n합성 테스트 아이디어"
    payload["blocks"][-1]["content"] = "\n\n".join(claim["text"] for claim in payload["claims"])
    tampered = DraftBundle.model_validate(payload)

    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_TEXT_COMPOSITION_INVALID"
    }


def test_claims_block_cannot_contain_extra_content() -> None:
    source = snapshot()
    bundle = populate(source)
    payload = bundle.model_dump(mode="python")
    payload["blocks"][-1]["content"] += "\n\n합성 테스트 아이디어"
    tampered = DraftBundle.model_validate(payload)

    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_BLOCK_CONTENT_MISMATCH"
    }


def test_claim_provenance_must_exactly_match_limitation_references() -> None:
    source = snapshot()
    bundle = populate(source)
    payload = bundle.model_dump(mode="python")
    payload["claims"][0]["provenance"]["source_references"] = ()
    tampered = DraftBundle.model_validate(payload)

    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_PROVENANCE_MISMATCH"
    }


def test_claims_block_provenance_must_exactly_match_all_limitations() -> None:
    source = snapshot()
    bundle = populate(source)
    payload = bundle.model_dump(mode="python")
    payload["blocks"][-1]["provenance"]["source_references"] = ()
    tampered = DraftBundle.model_validate(payload)

    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_BLOCK_PROVENANCE_MISMATCH"
    }


def test_each_limitation_requires_nonclaim_specification_support() -> None:
    source = snapshot()
    bundle = populate(source)
    payload = bundle.model_dump(mode="python")
    payload["blocks"][4]["assertions"] = tuple(
        assertion
        for assertion in payload["blocks"][4]["assertions"]
        if assertion["text"] != "합성 테스트 해결수단"
    )
    tampered = DraftBundle.model_validate(payload)

    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_SPECIFICATION_SUPPORT_MISSING"
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"solution": "중복 한정", "inventive_features": ("중복 한정",)},
        {"inventive_features": ("합성 특징 A", "합성   특징 a")},
    ],
)
def test_normalized_duplicate_scope_limitations_fail_closed(changes: dict[str, object]) -> None:
    source = snapshot(**changes)
    base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    with pytest.raises(DraftInputNotReadyError, match="not ready"):
        ConservativeClaimService().populate(source, base)


@pytest.mark.parametrize(
    ("invention_type", "expected_label"),
    [
        (
            InventionType.NEW_COMPOUND,
            "독립항 근거 골격(법률 문장화 전) — 발명 유형: 신규 화합물",
        ),
        (
            InventionType.SUBSTITUENT_SCOPE,
            "독립항 근거 골격(법률 문장화 전) — 발명 유형: 치환기 범위",
        ),
        (
            InventionType.COMPOSITION,
            "독립항 근거 골격(법률 문장화 전) — 발명 유형: 조성물",
        ),
        (
            InventionType.PERFORMANCE_IMPROVEMENT,
            "독립항 근거 골격(법률 문장화 전) — 발명 유형: 성능 개선",
        ),
    ],
)
def test_each_invention_type_uses_its_exact_neutral_claim_label(
    invention_type: InventionType,
    expected_label: str,
) -> None:
    structure_required = invention_type in {
        InventionType.NEW_COMPOUND,
        InventionType.SUBSTITUENT_SCOPE,
    }
    source = snapshot(
        invention_type=invention_type,
        **({"structure": StructureInput(smiles="CCO")} if structure_required else {}),
    )
    base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    if structure_required:
        result = RdkitChemistryService().assess(source)
        assert isinstance(result, ValidStructureAssessment)
        bundle = ConservativeClaimService().populate(
            source,
            base,
            structure_assessment=result,
            structure_assessment_resolver=lambda _snapshot: result,
        )
    else:
        bundle = ConservativeClaimService().populate(source, base)

    assert bundle.claims[0].text.splitlines()[0] == expected_label
    assert validate_claim_support(source, bundle) == ()


@pytest.mark.parametrize(
    "invention_type",
    [InventionType.COMPOSITION, InventionType.PERFORMANCE_IMPROVEMENT],
)
def test_optional_smiles_is_specification_only_and_excluded_from_claims(
    invention_type: InventionType,
) -> None:
    source = snapshot(
        invention_type=invention_type,
        structure=StructureInput(smiles="CCO"),
    )
    base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    result = RdkitChemistryService().assess(source)
    assert isinstance(result, ValidStructureAssessment)

    bundle = ConservativeClaimService().populate(
        source,
        base,
        structure_assessment=result,
        structure_assessment_resolver=lambda _snapshot: result,
    )

    solution_block = next(
        block for block in bundle.blocks if block.section is DraftSection.SOLUTION
    )
    assert "사용자 제공 대표 구조 SMILES\nCCO" in solution_block.content
    assert all("CCO" not in claim.text for claim in bundle.claims)
    assert all(
        limitation.text != "CCO"
        and all(
            not (
                isinstance(reference, InputFieldReference)
                and reference.field_path == "/representative_smiles"
            )
            for reference in limitation.support_references
        )
        for claim in bundle.claims
        for limitation in claim.limitations
    )
    assert "CCO" not in bundle.blocks[-1].content
    assert all(
        reference.field_path != "/representative_smiles"
        for reference in bundle.blocks[-1].provenance.source_references
        if isinstance(reference, InputFieldReference)
    )
    assert all(
        assertion.text != "CCO"
        and all(
            not (
                isinstance(reference, InputFieldReference)
                and reference.field_path == "/representative_smiles"
            )
            for reference in assertion.provenance.source_references
        )
        for assertion in bundle.blocks[-1].assertions
    )
    assert validate_claim_support(source, bundle) == ()


@pytest.mark.parametrize(
    ("invention_type", "claim_index"),
    [
        (InventionType.COMPOSITION, 0),
        (InventionType.PERFORMANCE_IMPROVEMENT, 1),
    ],
)
def test_optional_structure_cannot_be_forged_into_any_claim_scope(
    invention_type: InventionType,
    claim_index: int,
) -> None:
    source = snapshot(
        invention_type=invention_type,
        structure=StructureInput(smiles="CCO"),
    )
    bundle = populated_structure_bundle(source)
    payload = bundle.model_dump(mode="python")
    limitation = structure_limitation(source, identifier=780)
    claim = payload["claims"][claim_index]
    claim["limitations"] = (
        *claim["limitations"],
        limitation.model_dump(mode="python"),
    )
    claim["text"] = "\n".join(item["text"] for item in claim["limitations"])
    if claim_index == 0:
        claim["text"] = "\n".join((bundle.claims[0].text.splitlines()[0], claim["text"]))
    payload["blocks"][-1]["content"] = "\n\n".join(item["text"] for item in payload["claims"])
    append_structure_claim_assertions(payload, source, identifier=790)
    sync_aggregate_provenance(payload)
    tampered = DraftBundle.model_validate(payload)

    assert validate_anti_fabrication(source, tampered) == ()
    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_STRUCTURE_PLACEMENT_INVALID"
    }


@pytest.mark.parametrize(
    "invention_type",
    [InventionType.COMPOSITION, InventionType.PERFORMANCE_IMPROVEMENT],
)
def test_optional_structure_cannot_be_omitted_from_the_specification(
    invention_type: InventionType,
) -> None:
    source = snapshot(
        invention_type=invention_type,
        structure=StructureInput(smiles="CCO"),
    )
    bundle = populated_structure_bundle(source)
    payload = bundle.model_dump(mode="python")
    solution_block = next(
        block for block in payload["blocks"] if block["section"] is DraftSection.SOLUTION
    )
    solution_block["content"] = "\n".join(
        line
        for line in solution_block["content"].splitlines()
        if line not in {"사용자 제공 대표 구조 SMILES", "CCO"}
    )
    solution_block["assertions"] = tuple(
        assertion
        for assertion in solution_block["assertions"]
        if assertion["template_fragment_id"] is not TemplateFragmentId.REPRESENTATIVE_SMILES_LABEL
        and all(
            reference.get("field_path") != "/representative_smiles"
            for reference in assertion["provenance"]["source_references"]
        )
    )
    solution_block["provenance"]["source_references"] = tuple(
        reference
        for reference in solution_block["provenance"]["source_references"]
        if reference.get("field_path") != "/representative_smiles"
    )
    tampered = DraftBundle.model_validate(payload)

    assert validate_anti_fabrication(source, tampered) == ()
    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "STRUCTURE_SPECIFICATION_SUPPORT_INVALID"
    }


@pytest.mark.parametrize(
    ("invention_type", "operation"),
    [
        (InventionType.NEW_COMPOUND, "remove"),
        (InventionType.NEW_COMPOUND, "move"),
        (InventionType.NEW_COMPOUND, "duplicate"),
        (InventionType.SUBSTITUENT_SCOPE, "remove"),
        (InventionType.SUBSTITUENT_SCOPE, "move"),
        (InventionType.SUBSTITUENT_SCOPE, "duplicate"),
    ],
)
def test_required_structure_must_appear_exactly_once_in_independent_claim_one(
    invention_type: InventionType,
    operation: str,
) -> None:
    source = snapshot(
        invention_type=invention_type,
        structure=StructureInput(smiles="CCO"),
    )
    bundle = populated_structure_bundle(source)
    payload = bundle.model_dump(mode="python")
    claims = payload["claims"]
    independent = claims[0]
    structure_item = next(item for item in independent["limitations"] if item["text"] == "CCO")

    if operation in {"remove", "move"}:
        independent["limitations"] = tuple(
            item for item in independent["limitations"] if item["text"] != "CCO"
        )
        independent["text"] = "\n".join(
            (
                bundle.claims[0].text.splitlines()[0],
                *(item["text"] for item in independent["limitations"]),
            )
        )
    if operation in {"move", "duplicate"}:
        dependent = claims[1]
        moved_item = dict(structure_item)
        moved_item["limitation_id"] = UUID(int=795)
        dependent["limitations"] = (*dependent["limitations"], moved_item)
        dependent["text"] = "\n".join(item["text"] for item in dependent["limitations"])
    if operation == "remove":
        payload["blocks"][-1]["assertions"] = tuple(
            assertion
            for assertion in payload["blocks"][-1]["assertions"]
            if all(
                reference.get("field_path") != "/representative_smiles"
                for reference in assertion["provenance"]["source_references"]
            )
        )

    payload["blocks"][-1]["content"] = "\n\n".join(item["text"] for item in claims)
    sync_aggregate_provenance(payload)
    tampered = DraftBundle.model_validate(payload)

    assert {finding.code for finding in validate_claim_support(source, tampered)} == {
        "CLAIM_STRUCTURE_PLACEMENT_INVALID"
    }
    assert validate_anti_fabrication(source, tampered) == ()


@pytest.mark.parametrize(
    "invention_type",
    [InventionType.COMPOSITION, InventionType.PERFORMANCE_IMPROVEMENT],
)
def test_optional_smiles_equal_to_solution_is_not_treated_as_duplicate_claim_scope(
    invention_type: InventionType,
) -> None:
    source = snapshot(
        invention_type=invention_type,
        solution="CCO",
        structure=StructureInput(smiles="CCO"),
    )
    base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    result = RdkitChemistryService().assess(source)
    assert isinstance(result, ValidStructureAssessment)

    bundle = ConservativeClaimService().populate(
        source,
        base,
        structure_assessment=result,
        structure_assessment_resolver=lambda _snapshot: result,
    )

    assert bundle.claims[0].limitations[0].text == "CCO"
    solution_reference = bundle.claims[0].limitations[0].support_references[0]
    assert isinstance(solution_reference, InputFieldReference)
    assert solution_reference.field_path == "/solution"
    assert all(
        reference.field_path != "/representative_smiles"
        for claim in bundle.claims
        for limitation in claim.limitations
        for reference in limitation.support_references
        if isinstance(reference, InputFieldReference)
    )
    assert validate_claim_support(source, bundle) == ()
