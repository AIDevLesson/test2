from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import UUID

import pytest
from patentpilot.adapters.chemistry import RdkitChemistryService
from patentpilot.adapters.generation import legacy_claim_service
from patentpilot.adapters.generation.legacy_claim_service import (
    LEGACY_CLAIM_TEMPLATE_VERSION,
    LegacyConservativeClaimService,
)
from patentpilot.adapters.generation.legacy_claim_support import (
    validate_legacy_claim_support,
)
from patentpilot.adapters.generation.legacy_mock_provider import (
    LEGACY_DRAFT_TEMPLATE_VERSION,
    LegacyGroundedMockDraftProvider,
)
from patentpilot.domain import (
    MISSING_INPUT_MARKER,
    ClaimDraft,
    DraftBlock,
    DraftBundle,
    DraftSection,
    InputSnapshot,
    InventionType,
    StructureInput,
    UserInventionInput,
    ValidStructureAssessment,
    validate_anti_fabrication,
)
from patentpilot.ports.generation import UnsafeDraftError

CASE_ID = UUID("00000000-0000-0000-0000-000000000601")
SNAPSHOT_ID = UUID("00000000-0000-0000-0000-000000000602")
RUN_ID = UUID("00000000-0000-0000-0000-000000000603")


def _snapshot(**changes: object) -> InputSnapshot:
    payload: dict[str, object] = {
        "invention_title": "합성 테스트 OLED 발명",
        "invention_type": InventionType.COMPOSITION,
        "technical_field": "합성 테스트 OLED 기술분야",
        "invention_idea": "합성 테스트 발명 아이디어",
        "problem": "합성 테스트 해결과제",
        "solution": "합성 테스트 해결수단",
        "inventive_features": ("합성 테스트 특징 A", "합성 테스트 특징 B"),
    }
    payload.update(changes)
    return InputSnapshot.from_user_input(
        case_id=CASE_ID,
        case_version=1,
        snapshot_id=SNAPSHOT_ID,
        created_at=datetime(2099, 1, 1, tzinfo=UTC),
        user_input=UserInventionInput.model_validate(payload),
    )


def test_legacy_provider_matches_the_historical_v1_golden_output() -> None:
    source = _snapshot()
    provider = LegacyGroundedMockDraftProvider()

    first = provider.generate(source, run_id=RUN_ID)
    second = provider.generate(source, run_id=RUN_ID)

    assert LEGACY_DRAFT_TEMPLATE_VERSION == "grounded-mock-v1"
    assert first == second
    assert first.model_dump_json() == second.model_dump_json()
    assert hashlib.sha256(first.model_dump_json().encode()).hexdigest() == (
        "9705ccb20273a9cd865a0b77f547ff753f6c7168e983b703ee0433654f6a515c"
    )
    assert tuple(str(block.block_id) for block in first.blocks) == (
        "8745ba19-80b1-5950-935f-15798ce8611b",
        "9a93b010-10fd-59d4-aa40-63c306540a42",
        "f0341d21-4ef9-570c-9bf6-1e20ac8d4e37",
        "1f957ee5-5a01-59bc-a6f1-64dd3739d8ad",
        "b5785f75-aa23-5d0a-8eb1-6faa365aa896",
        "51d50cb1-4b08-5165-abe8-a7a25ed46243",
        "2243fc51-cca3-5155-91b5-f0e09ee5531d",
        "0f06b0d3-a3da-5db9-a066-5c6224f16bfe",
    )
    assert tuple(block.content for block in first.blocks) == (
        "합성 테스트 OLED 발명",
        "합성 테스트 OLED 기술분야",
        MISSING_INPUT_MARKER,
        "합성 테스트 해결과제",
        "합성 테스트 해결수단",
        MISSING_INPUT_MARKER,
        MISSING_INPUT_MARKER,
        MISSING_INPUT_MARKER,
    )
    assert tuple(block.section for block in first.blocks) == tuple(DraftSection)
    assert tuple(reference.field_path for reference in first.generation_input_references) == (
        "/invention_type",
        "/technical_field",
        "/invention_idea",
        "/problem",
        "/solution",
        "/inventive_features/0",
        "/inventive_features/1",
    )
    assert validate_anti_fabrication(source, first) == ()


def test_legacy_claim_candidate_keeps_exact_v1_ids_but_fails_current_spec_support(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _snapshot()
    base = LegacyGroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    monkeypatch.setattr(
        legacy_claim_service,
        "validate_legacy_claim_support",
        lambda _snapshot, _candidate: (),
    )
    candidate = LegacyConservativeClaimService().populate(source, base)

    assert LEGACY_CLAIM_TEMPLATE_VERSION == "conservative-claim-v1"
    assert "CLAIM_SPECIFICATION_SUPPORT_MISSING" in {
        finding.code for finding in validate_legacy_claim_support(source, candidate)
    }
    assert validate_anti_fabrication(source, candidate) == ()
    assert str(candidate.claims[0].claim_id) == "3ae065ad-f119-5936-aa06-a64ef9df2a9b"
    assert str(candidate.claims[0].limitations[0].limitation_id) == (
        "7399f1d7-023f-5850-a211-d779f8c8b25c"
    )
    assert str(candidate.claims[1].claim_id) == "ba3094fd-6734-50e7-b8df-ecffb8cbf838"
    assert str(candidate.claims[1].limitations[0].limitation_id) == (
        "e6ffd30e-b290-53cf-81f4-0a42b0607bb3"
    )
    assert candidate.claims[0].text == "합성 테스트 해결수단"
    assert candidate.blocks[-1].content == "\n".join(
        (
            "합성 테스트 해결수단",
            "합성 테스트 특징 A",
            "합성 테스트 특징 B",
        )
    )


def test_legacy_support_rejects_tampered_v1_claim_and_claim_block_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _snapshot()
    base = LegacyGroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    monkeypatch.setattr(
        legacy_claim_service,
        "validate_legacy_claim_support",
        lambda _snapshot, _candidate: (),
    )
    candidate = LegacyConservativeClaimService().populate(source, base)

    claim_payload = candidate.claims[0].model_dump()
    claim_payload["text"] = f"{candidate.claims[0].text} 임의 문구"
    altered_claim = ClaimDraft.model_validate(claim_payload)
    claims_block_payload = candidate.blocks[-1].model_dump()
    claims_block_payload["content"] = candidate.blocks[-1].content.replace(
        candidate.claims[0].text,
        altered_claim.text,
        1,
    )
    altered_claims_block = DraftBlock.model_validate(claims_block_payload)
    altered_claims_payload = candidate.model_dump()
    altered_claims_payload["claims"] = (altered_claim, *candidate.claims[1:])
    altered_claims_payload["blocks"] = (
        *candidate.blocks[:-1],
        altered_claims_block,
    )
    altered_claims = DraftBundle.model_validate(altered_claims_payload)
    claim_findings = validate_legacy_claim_support(source, altered_claims)

    block_payload = candidate.blocks[-1].model_dump()
    block_payload["content"] = f"{candidate.blocks[-1].content}\n임의 문구"
    altered_block = DraftBlock.model_validate(block_payload)
    altered_blocks_payload = candidate.model_dump()
    altered_blocks_payload["blocks"] = (*candidate.blocks[:-1], altered_block)
    altered_blocks = DraftBundle.model_validate(altered_blocks_payload)
    block_findings = validate_legacy_claim_support(source, altered_blocks)

    assert "CLAIM_TEXT_COMPOSITION_INVALID" in {finding.code for finding in claim_findings}
    assert "CLAIM_BLOCK_CONTENT_MISMATCH" in {finding.code for finding in block_findings}


def test_legacy_optional_structure_claim_fails_closed_under_dec_027() -> None:
    source = _snapshot(structure=StructureInput(smiles="CCO"))
    base = LegacyGroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    assessment = RdkitChemistryService().assess(source)
    assert isinstance(assessment, ValidStructureAssessment)

    with pytest.raises(UnsafeDraftError) as error:
        LegacyConservativeClaimService().populate(
            source,
            base,
            structure_assessment=assessment,
            structure_assessment_resolver=lambda _snapshot: assessment,
        )

    assert "CLAIM_STRUCTURE_PLACEMENT_INVALID" in error.value.finding_codes
    assert "STRUCTURE_SPECIFICATION_SUPPORT_INVALID" in error.value.finding_codes
