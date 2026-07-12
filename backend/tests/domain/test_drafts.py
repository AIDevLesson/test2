from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

import pytest
from patentpilot.domain import (
    MISSING_INPUT_MARKER,
    PRIOR_ART_NOTICE,
    AssertionKind,
    ClaimDraft,
    ClaimKind,
    ClaimLimitation,
    DraftBlock,
    DraftBundle,
    DraftSection,
    InputFieldReference,
    InputSnapshot,
    Provenance,
    ProvenanceStatus,
    TechnicalAssertion,
    TemplateFragmentId,
)
from pydantic import ValidationError


def test_draft_bundle_requires_exact_canonical_sections(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    bundle = bundle_factory(snapshot_factory())

    assert tuple(block.section for block in bundle.blocks) == tuple(DraftSection)
    assert tuple(block.sequence for block in bundle.blocks) == tuple(range(1, 9))
    assert bundle.prior_art_notice == PRIOR_ART_NOTICE

    payload = bundle.model_dump(mode="python")
    payload["blocks"] = tuple(reversed(bundle.blocks))
    with pytest.raises(ValidationError):
        DraftBundle.model_validate(payload)


def test_draft_aggregate_node_budget_is_bounded(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    bundle = bundle_factory(snapshot_factory())
    payload = bundle.model_dump(mode="python")
    for block_index, block in enumerate(payload["blocks"]):
        block["content"] = "합"
        block["provenance"] = Provenance(status=ProvenanceStatus.MODEL_SUGGESTED).model_dump(
            mode="python"
        )
        block["assertions"] = (
            tuple(
                TechnicalAssertion(
                    assertion_id=UUID(int=920_000 + block_index * 100 + index),
                    kind=AssertionKind.EXPERIMENTAL_FACT,
                    text="합",
                    provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
                )
                for index in range(50)
            )
            if block_index < 2
            else ()
        )
    payload["claims"] = tuple(
        ClaimDraft(
            claim_id=UUID(int=930_000 + number),
            case_id=bundle.case_id,
            snapshot_id=bundle.snapshot_id,
            run_id=bundle.run_id,
            number=number,
            kind=ClaimKind.INDEPENDENT,
            text="합",
            limitations=tuple(
                ClaimLimitation(
                    limitation_id=UUID(int=940_000 + number * 100 + index),
                    text="합",
                    provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
                )
                for index in range(30)
            ),
            provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
        )
        for number in range(1, 31)
    )

    with pytest.raises(ValidationError, match="bounded validation budget"):
        DraftBundle.model_validate(payload)


def test_draft_aggregate_reference_budget_is_bounded(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory()
    bundle = bundle_factory(snapshot)
    payload = bundle.model_dump(mode="python")
    payload["blocks"][-1]["content"] = "합"
    payload["blocks"][-1]["provenance"] = Provenance(
        status=ProvenanceStatus.MODEL_SUGGESTED
    ).model_dump(mode="python")
    reference = snapshot.inputs.solution.provenance.source_references[0]
    reference_heavy_provenance = Provenance(
        status=ProvenanceStatus.NEEDS_REVIEW,
        source_references=(reference,) * 100,
    )
    limitations = tuple(
        ClaimLimitation(
            limitation_id=UUID(int=950_000 + index),
            text="합",
            provenance=reference_heavy_provenance,
            support_references=(reference,) * 100,
        )
        for index in range(51)
    )
    payload["claims"] = tuple(
        ClaimDraft(
            claim_id=UUID(int=960_000 + claim_index),
            case_id=bundle.case_id,
            snapshot_id=bundle.snapshot_id,
            run_id=bundle.run_id,
            number=claim_index,
            kind=ClaimKind.INDEPENDENT,
            text="합",
            limitations=limitations[start : start + 26],
            provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
        )
        for claim_index, start in ((1, 0), (2, 26))
    )

    with pytest.raises(ValidationError, match="bounded validation budget"):
        DraftBundle.model_validate(payload)


def test_draft_bundle_rejects_missing_or_extra_schema_fields(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    bundle = bundle_factory(snapshot_factory())
    payload = bundle.model_dump(mode="python")
    payload["blocks"] = bundle.blocks[:-1]
    with pytest.raises(ValidationError):
        DraftBundle.model_validate(payload)

    payload = bundle.model_dump(mode="python")
    payload["unexpected"] = "unsafe"
    with pytest.raises(ValidationError):
        DraftBundle.model_validate(payload)


def test_missing_marker_and_provenance_must_match_exactly(
    snapshot_factory: Callable[..., InputSnapshot],
    blocks_factory: Callable[..., tuple[DraftBlock, ...]],
) -> None:
    snapshot = snapshot_factory()

    with pytest.raises(ValidationError):
        blocks_factory(
            snapshot,
            changes={
                DraftSection.BACKGROUND: {
                    "provenance": Provenance(status=ProvenanceStatus.MODEL_SUGGESTED)
                }
            },
        )
    with pytest.raises(ValidationError):
        blocks_factory(
            snapshot,
            changes={
                DraftSection.BACKGROUND: {
                    "content": "빈 입력을 임의로 채운 내용",
                    "provenance": Provenance(status=ProvenanceStatus.MISSING_INPUT),
                }
            },
        )


def test_formatting_assertion_requires_versioned_allowlist_fragment() -> None:
    provenance = Provenance(status=ProvenanceStatus.MODEL_SUGGESTED)

    assertion = TechnicalAssertion(
        assertion_id=UUID(int=401),
        kind=AssertionKind.FORMATTING,
        text="법률 검토 전 초안",
        provenance=provenance,
        template_fragment_id=TemplateFragmentId.DRAFT_REVIEW_WARNING,
    )
    assert assertion.template_fragment_id is TemplateFragmentId.DRAFT_REVIEW_WARNING

    with pytest.raises(ValidationError):
        TechnicalAssertion(
            assertion_id=UUID(int=402),
            kind=AssertionKind.FORMATTING,
            text="임의 템플릿",
            provenance=provenance,
        )
    with pytest.raises(ValidationError):
        TechnicalAssertion(
            assertion_id=UUID(int=403),
            kind=AssertionKind.LEGAL,
            text="임의 법률 주장",
            provenance=provenance,
            template_fragment_id=TemplateFragmentId.DRAFT_REVIEW_WARNING,
        )
    with pytest.raises(ValidationError):
        TechnicalAssertion(
            assertion_id=UUID(int=412),
            kind=AssertionKind.FORMATTING,
            text="임의 기술 문구",
            provenance=provenance,
            template_fragment_id=TemplateFragmentId.DRAFT_REVIEW_WARNING,
        )


def test_assertion_must_be_an_exact_substring_of_block(
    snapshot_factory: Callable[..., InputSnapshot],
    blocks_factory: Callable[..., tuple[DraftBlock, ...]],
) -> None:
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=404),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text="본문에 없는 수치 주장",
        provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
    )

    with pytest.raises(ValidationError):
        blocks_factory(
            snapshot_factory(),
            changes={DraftSection.EFFECTS: {"assertions": (assertion,)}},
        )


def make_limitation() -> ClaimLimitation:
    return ClaimLimitation(
        limitation_id=UUID(int=405),
        text="합성 테스트 한정",
        provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
    )


def test_claim_dto_enforces_parent_shape_without_preimplementing_graph_policy(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    bundle = bundle_factory(snapshot_factory())
    base: dict[str, object] = {
        "case_id": bundle.case_id,
        "snapshot_id": bundle.snapshot_id,
        "run_id": bundle.run_id,
        "text": "합성 테스트 한정을 포함하는 청구항",
        "limitations": (make_limitation(),),
        "provenance": Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
    }

    independent = ClaimDraft.model_validate(
        {**base, "claim_id": UUID(int=406), "number": 1, "kind": ClaimKind.INDEPENDENT}
    )
    dependent = ClaimDraft.model_validate(
        {
            **base,
            "claim_id": UUID(int=407),
            "number": 2,
            "kind": ClaimKind.DEPENDENT,
            "parent_number": 1,
        }
    )

    assert independent.parent_number is None
    assert dependent.parent_number == 1
    assert dependent.limitations[0].support_references == ()
    with pytest.raises(ValidationError):
        ClaimDraft.model_validate(
            {
                **base,
                "claim_id": UUID(int=411),
                "number": 1,
                "kind": ClaimKind.DEPENDENT,
                "parent_number": 2,
            }
        )
    with pytest.raises(ValidationError):
        ClaimDraft.model_validate(
            {**base, "claim_id": UUID(int=408), "number": 2, "kind": ClaimKind.DEPENDENT}
        )
    with pytest.raises(ValidationError):
        ClaimDraft.model_validate(
            {
                **base,
                "claim_id": UUID(int=409),
                "number": 1,
                "kind": ClaimKind.INDEPENDENT,
                "parent_number": 1,
            }
        )


def test_populated_claims_cannot_keep_missing_claims_block(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    bundle = bundle_factory(snapshot_factory())
    claim = ClaimDraft(
        claim_id=UUID(int=410),
        case_id=bundle.case_id,
        snapshot_id=bundle.snapshot_id,
        run_id=bundle.run_id,
        number=1,
        kind=ClaimKind.INDEPENDENT,
        text="합성 테스트 한정을 포함하는 청구항",
        limitations=(make_limitation(),),
        provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
    )
    payload = bundle.model_dump(mode="python")
    payload["claims"] = (claim,)

    with pytest.raises(ValidationError):
        DraftBundle.model_validate(payload)
    assert bundle.blocks[-1].content == MISSING_INPUT_MARKER


def test_claim_provenance_cannot_cross_case_or_snapshot_boundary(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory()
    bundle = bundle_factory(
        snapshot,
        changes={
            DraftSection.CLAIMS: {
                "content": "합성 테스트 한정을 포함하는 청구항",
                "provenance": Provenance(status=ProvenanceStatus.MODEL_SUGGESTED),
            }
        },
    )
    wrong_reference = InputFieldReference(
        case_id=UUID(int=999),
        snapshot_id=snapshot.snapshot_id,
        field_path="/solution",
        value_sha256="0" * 64,
    )
    claim = ClaimDraft(
        claim_id=UUID(int=413),
        case_id=bundle.case_id,
        snapshot_id=bundle.snapshot_id,
        run_id=bundle.run_id,
        number=1,
        kind=ClaimKind.INDEPENDENT,
        text="합성 테스트 한정을 포함하는 청구항",
        limitations=(make_limitation(),),
        provenance=Provenance(
            status=ProvenanceStatus.USER_CONFIRMED,
            source_references=(wrong_reference,),
        ),
    )
    payload = bundle.model_dump(mode="python")
    payload["claims"] = (claim,)

    with pytest.raises(ValidationError):
        DraftBundle.model_validate(payload)


def test_draft_aggregate_rejects_duplicate_entity_identities_and_references(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    bundle = bundle_factory(snapshot_factory())

    duplicate_block_payload = bundle.model_dump(mode="python")
    duplicate_block_payload["blocks"][1]["block_id"] = duplicate_block_payload["blocks"][0][
        "block_id"
    ]
    with pytest.raises(ValidationError):
        DraftBundle.model_validate(duplicate_block_payload)

    duplicate_reference_payload = bundle.model_dump(mode="python")
    references = list(duplicate_reference_payload["generation_input_references"])
    references[-1] = references[0]
    duplicate_reference_payload["generation_input_references"] = tuple(references)
    with pytest.raises(ValidationError):
        DraftBundle.model_validate(duplicate_reference_payload)

    duplicate_assertion_id = UUID(int=801)
    assertions = (
        TechnicalAssertion(
            assertion_id=duplicate_assertion_id,
            kind=AssertionKind.EXPERIMENTAL_FACT,
            text="합성 A",
            provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
        ),
        TechnicalAssertion(
            assertion_id=duplicate_assertion_id,
            kind=AssertionKind.EXPERIMENTAL_FACT,
            text="합성 B",
            provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
        ),
    )
    with pytest.raises(ValidationError):
        bundle_factory(
            snapshot_factory(),
            changes={
                DraftSection.TECHNICAL_FIELD: {
                    "content": "합성 A; 합성 B",
                    "provenance": Provenance(status=ProvenanceStatus.MODEL_SUGGESTED),
                    "assertions": assertions,
                }
            },
        )


def test_claim_and_limitation_identities_and_numbers_are_unique(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory()
    claim_texts = ("합성 한정 A", "합성 한정 B")
    base_bundle = bundle_factory(
        snapshot,
        changes={
            DraftSection.CLAIMS: {
                "content": "; ".join(claim_texts),
                "provenance": Provenance(status=ProvenanceStatus.MODEL_SUGGESTED),
            }
        },
    )

    def make_claim(
        *,
        claim_id: UUID,
        number: int,
        limitation_id: UUID,
        text: str,
    ) -> ClaimDraft:
        return ClaimDraft(
            claim_id=claim_id,
            case_id=base_bundle.case_id,
            snapshot_id=base_bundle.snapshot_id,
            run_id=base_bundle.run_id,
            number=number,
            kind=ClaimKind.INDEPENDENT,
            text=text,
            limitations=(
                ClaimLimitation(
                    limitation_id=limitation_id,
                    text=text,
                    provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
                ),
            ),
            provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
        )

    first = make_claim(
        claim_id=UUID(int=802),
        number=1,
        limitation_id=UUID(int=803),
        text=claim_texts[0],
    )
    duplicate_claim_id = make_claim(
        claim_id=first.claim_id,
        number=2,
        limitation_id=UUID(int=804),
        text=claim_texts[1],
    )
    duplicate_number = make_claim(
        claim_id=UUID(int=805),
        number=1,
        limitation_id=UUID(int=806),
        text=claim_texts[1],
    )
    duplicate_limitation_id = make_claim(
        claim_id=UUID(int=807),
        number=2,
        limitation_id=first.limitations[0].limitation_id,
        text=claim_texts[1],
    )

    for second in (duplicate_claim_id, duplicate_number, duplicate_limitation_id):
        payload = base_bundle.model_dump(mode="python")
        payload["claims"] = (first, second)
        with pytest.raises(ValidationError):
            DraftBundle.model_validate(payload)


@pytest.mark.parametrize("invalid_text", [" ", "\u200b", "---"])
def test_substantive_draft_text_rejects_blank_or_invisible_content(
    invalid_text: str,
    snapshot_factory: Callable[..., InputSnapshot],
    blocks_factory: Callable[..., tuple[DraftBlock, ...]],
) -> None:
    with pytest.raises(ValidationError):
        TechnicalAssertion(
            assertion_id=UUID(int=808),
            kind=AssertionKind.EXPERIMENTAL_FACT,
            text=invalid_text,
            provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
        )
    with pytest.raises(ValidationError):
        ClaimLimitation(
            limitation_id=UUID(int=809),
            text=invalid_text,
            provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
        )
    with pytest.raises(ValidationError):
        blocks_factory(
            snapshot_factory(),
            changes={
                DraftSection.TECHNICAL_FIELD: {
                    "content": invalid_text,
                    "provenance": Provenance(status=ProvenanceStatus.MODEL_SUGGESTED),
                }
            },
        )


@pytest.mark.parametrize("invalid_number", [True, "1", 1.0])
def test_claim_number_and_block_sequence_are_strict_integers(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    invalid_number: object,
) -> None:
    bundle = bundle_factory(snapshot_factory())
    block_payload = bundle.blocks[0].model_dump(mode="python")
    block_payload["sequence"] = invalid_number
    with pytest.raises(ValidationError):
        DraftBlock.model_validate(block_payload)

    claim_payload = {
        "claim_id": UUID(int=810),
        "case_id": bundle.case_id,
        "snapshot_id": bundle.snapshot_id,
        "run_id": bundle.run_id,
        "number": invalid_number,
        "kind": ClaimKind.INDEPENDENT,
        "text": "합성 한정",
        "limitations": (make_limitation(),),
        "provenance": Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
    }
    with pytest.raises(ValidationError):
        ClaimDraft.model_validate(claim_payload)


def test_draft_aggregate_text_budget_is_bounded(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    bundle = bundle_factory(snapshot_factory())
    payload = bundle.model_dump(mode="python")
    block_text = "합" * 20_000
    claim_text = "합" * 10_000
    limitation_text = "합" * 5_000
    for block in payload["blocks"]:
        block["content"] = block_text
        block["provenance"] = Provenance(status=ProvenanceStatus.MODEL_SUGGESTED).model_dump(
            mode="python"
        )
        block["assertions"] = ()
    payload["claims"] = tuple(
        ClaimDraft(
            claim_id=UUID(int=900_000 + number),
            case_id=bundle.case_id,
            snapshot_id=bundle.snapshot_id,
            run_id=bundle.run_id,
            number=number,
            kind=ClaimKind.INDEPENDENT,
            text=claim_text,
            limitations=(
                ClaimLimitation(
                    limitation_id=UUID(int=910_000 + number),
                    text=limitation_text,
                    provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
                ),
            ),
            provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
        )
        for number in range(1, 31)
    )

    with pytest.raises(ValidationError, match="bounded validation budget"):
        DraftBundle.model_validate(payload)
