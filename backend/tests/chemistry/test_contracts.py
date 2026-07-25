from __future__ import annotations

import hashlib
import zlib
from datetime import UTC, datetime
from io import BytesIO
from typing import cast
from uuid import UUID

import pytest
from patentpilot.domain import (
    CANONICALIZATION_SCHEME,
    STRUCTURE_POLICY_VERSION,
    DepictionFailure,
    DepictionFailureCode,
    InputFieldReference,
    InputSnapshot,
    InventionType,
    NonValidStructureAssessment,
    RenderedPng,
    StructureAssessment,
    StructureAssessmentOutcome,
    StructureAssessmentResult,
    StructureFailureCode,
    StructureInput,
    StructureValidationStatus,
    UserInventionInput,
    ValidStructureAssessment,
    compute_canonical_sha256,
    compute_structure_key_sha256,
    validate_generation_readiness,
)
from patentpilot.domain.base import value_sha256
from patentpilot.domain.structures import NonValidOutcome
from PIL import Image
from pydantic import SecretBytes, ValidationError

CASE_ID = UUID("00000000-0000-0000-0000-000000000401")
SNAPSHOT_ID = UUID("00000000-0000-0000-0000-000000000402")
TOOL_VERSION = "2026.3.3"


def corrupt_png_idat_with_valid_chunk_crc(content: bytes) -> bytes:
    chunk_type_offset = content.index(b"IDAT")
    length_offset = chunk_type_offset - 4
    length = int.from_bytes(content[length_offset:chunk_type_offset], "big")
    data_start = chunk_type_offset + 4
    data_end = data_start + length
    corrupted = bytearray(content)
    corrupted[data_start] ^= 1
    crc = zlib.crc32(bytes(corrupted[chunk_type_offset:data_end])) & 0xFFFFFFFF
    corrupted[data_end : data_end + 4] = crc.to_bytes(4, "big")
    return bytes(corrupted)


def make_snapshot(
    smiles: str,
    *,
    case_id: UUID = CASE_ID,
    snapshot_id: UUID = SNAPSHOT_ID,
) -> InputSnapshot:
    return InputSnapshot.from_user_input(
        case_id=case_id,
        case_version=1,
        snapshot_id=snapshot_id,
        created_at=datetime(2099, 1, 1, tzinfo=UTC),
        user_input=UserInventionInput(
            invention_title="합성 구조 계약 테스트",
            invention_type=InventionType.NEW_COMPOUND,
            technical_field="합성 OLED 구조 계약 테스트 분야",
            invention_idea="합성 구조 계약을 검증한다.",
            problem="구조 source 혼합을 방지한다.",
            solution="정확한 snapshot reference를 사용한다.",
            inventive_features=("합성 구조 reference 일치",),
            structure=StructureInput(smiles=smiles),
        ),
    )


def make_valid(
    snapshot: InputSnapshot,
    *,
    canonical: str = "CCO",
    tool_version: str = TOOL_VERSION,
) -> ValidStructureAssessment:
    source_reference = snapshot.representative_smiles_reference()
    assert source_reference is not None
    return ValidStructureAssessment(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        source_reference=source_reference,
        tool_version=tool_version,
        canonical_isomeric_smiles=canonical,
        canonical_sha256=compute_canonical_sha256(canonical),
        structure_key_sha256=compute_structure_key_sha256(
            canonicalization_scheme=CANONICALIZATION_SCHEME,
            policy_version=STRUCTURE_POLICY_VERSION,
            tool_version=tool_version,
            canonical_isomeric_smiles=canonical,
        ),
        atom_count=3,
        bond_count=2,
        component_count=1,
    )


def make_non_valid(
    snapshot: InputSnapshot,
    *,
    outcome: NonValidOutcome,
    code: StructureFailureCode,
) -> NonValidStructureAssessment:
    source_reference = snapshot.representative_smiles_reference()
    assert source_reference is not None
    return NonValidStructureAssessment(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        source_reference=source_reference,
        outcome=outcome,
        code=code,
    )


def test_valid_identity_uses_exact_versioned_serialization_and_hides_canonical() -> None:
    snapshot = make_snapshot("OCC")
    result = make_valid(snapshot)
    source_reference = snapshot.representative_smiles_reference()
    assert source_reference is not None
    exact_material = b"".join(
        (
            b"patentpilot-structure-key-v1\x00",
            CANONICALIZATION_SCHEME.encode(),
            b"\x00",
            STRUCTURE_POLICY_VERSION.encode(),
            b"\x00",
            TOOL_VERSION.encode(),
            b"\x00",
            b"CCO",
        )
    )

    assert result.source_reference == source_reference
    assert source_reference.field_path == "/representative_smiles"
    assert source_reference.value_sha256 == value_sha256("OCC")
    assert result.canonical_sha256 == hashlib.sha256(b"CCO").hexdigest()
    assert result.structure_key_sha256 == hashlib.sha256(exact_material).hexdigest()
    assert "CCO" not in repr(result)
    assert "OCC" not in repr(result)


@pytest.mark.parametrize("field_name", ["canonical_sha256", "structure_key_sha256"])
def test_valid_identity_rejects_tampered_hashes(field_name: str) -> None:
    result = make_valid(make_snapshot("CCO"))
    payload = result.model_dump(mode="python")
    payload[field_name] = "0" * 64

    with pytest.raises(ValidationError):
        ValidStructureAssessment.model_validate(payload)


def test_valid_contract_rejects_multicomponent_result() -> None:
    result = make_valid(make_snapshot("CCO"))
    payload = result.model_dump(mode="python")
    payload["component_count"] = 2

    with pytest.raises(ValidationError):
        ValidStructureAssessment.model_validate(payload)


def test_all_results_require_exact_snapshot_source_binding() -> None:
    snapshot = make_snapshot("CCO")
    result = make_valid(snapshot)
    wrong_reference = InputFieldReference(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        field_path="/solution",
        value_sha256=result.source_reference.value_sha256,
    )
    payload = result.model_dump(mode="python")
    payload["source_reference"] = wrong_reference

    with pytest.raises(ValidationError):
        ValidStructureAssessment.model_validate(payload)


@pytest.mark.parametrize(
    ("outcome", "code"),
    [
        (StructureAssessmentOutcome.INVALID, StructureFailureCode.SMILES_PARSE_FAILED),
        (
            StructureAssessmentOutcome.AMBIGUOUS,
            StructureFailureCode.STEREOCHEMISTRY_UNSPECIFIED,
        ),
        (
            StructureAssessmentOutcome.AMBIGUOUS,
            StructureFailureCode.MULTICOMPONENT_STRUCTURE_AMBIGUOUS,
        ),
        (
            StructureAssessmentOutcome.UNSUPPORTED,
            StructureFailureCode.STRUCTURE_FEATURE_UNSUPPORTED,
        ),
        (
            StructureAssessmentOutcome.BUDGET_EXCEEDED,
            StructureFailureCode.STRUCTURE_LIMIT_EXCEEDED,
        ),
        (
            StructureAssessmentOutcome.FAILED,
            StructureFailureCode.CHEMISTRY_INTERNAL_FAILURE,
        ),
    ],
)
def test_non_valid_contract_has_static_code_and_no_identity_payload(
    outcome: NonValidOutcome,
    code: StructureFailureCode,
) -> None:
    result = make_non_valid(make_snapshot("SYNTHETIC-SMILES-SENTINEL"), outcome=outcome, code=code)

    assert set(type(result).model_fields) == {
        "case_id",
        "snapshot_id",
        "source_reference",
        "outcome",
        "code",
    }
    assert "SYNTHETIC-SMILES-SENTINEL" not in repr(result)
    with pytest.raises(ValidationError):
        NonValidStructureAssessment.model_validate(
            {
                **result.model_dump(mode="python"),
                "canonical_isomeric_smiles": "CCO",
            }
        )


def test_failure_code_cannot_be_reclassified_under_another_outcome() -> None:
    snapshot = make_snapshot("C1CC")

    with pytest.raises(ValidationError):
        make_non_valid(
            snapshot,
            outcome=StructureAssessmentOutcome.INVALID,
            code=StructureFailureCode.CHEMISTRY_INTERNAL_FAILURE,
        )


def test_old_structure_assessment_binds_exact_reference_and_bridges_valid_result() -> None:
    snapshot = make_snapshot("CCO")
    valid_result = make_valid(snapshot)
    pending = StructureAssessment.pending_for(snapshot)
    bridged = StructureAssessment.from_result(
        valid_result,
        assessed_at=datetime(2099, 1, 2, tzinfo=UTC),
    )

    assert pending.matches(snapshot)
    assert pending.status is StructureValidationStatus.NOT_VALIDATED
    assert bridged.matches(snapshot)
    assert bridged.status is StructureValidationStatus.VALID
    unverified = validate_generation_readiness(snapshot, valid_result)
    verified = validate_generation_readiness(
        snapshot,
        valid_result,
        structure_assessment_resolver=lambda _snapshot: valid_result,
    )
    legacy = validate_generation_readiness(
        snapshot,
        cast(StructureAssessmentResult, bridged),
        structure_assessment_resolver=lambda _snapshot: valid_result,
    )
    assert not unverified.can_generate
    assert {finding.code for finding in unverified.findings} == {"STRUCTURE_ASSESSMENT_MISMATCH"}
    assert verified.can_generate
    assert not legacy.can_generate
    assert {finding.code for finding in legacy.findings} == {"STRUCTURE_ASSESSMENT_MISMATCH"}


def test_model_construct_tampering_cannot_unlock_readiness() -> None:
    snapshot = make_snapshot("CCO")
    valid = make_valid(snapshot)
    payload = valid.model_dump(mode="python")
    payload["structure_key_sha256"] = "0" * 64
    tampered = ValidStructureAssessment.model_construct(**payload)

    with pytest.raises(ValidationError):
        StructureAssessment.from_result(tampered)
    readiness = validate_generation_readiness(
        snapshot,
        tampered,
        structure_assessment_resolver=lambda _snapshot: valid,
    )
    assert not readiness.can_generate
    assert {finding.code for finding in readiness.findings} == {"STRUCTURE_ASSESSMENT_MISMATCH"}


def test_forged_valid_result_cannot_unlock_invalid_source_smiles() -> None:
    snapshot = make_snapshot("C1CC")
    forged = make_valid(snapshot, canonical="CCO")
    actual_failure = make_non_valid(
        snapshot,
        outcome=StructureAssessmentOutcome.INVALID,
        code=StructureFailureCode.SMILES_PARSE_FAILED,
    )

    readiness = validate_generation_readiness(
        snapshot,
        forged,
        structure_assessment_resolver=lambda _snapshot: actual_failure,
    )

    assert not readiness.can_generate
    assert {finding.code for finding in readiness.findings} == {"STRUCTURE_ASSESSMENT_MISMATCH"}


@pytest.mark.parametrize(
    ("outcome", "code", "expected_status"),
    [
        (
            StructureAssessmentOutcome.INVALID,
            StructureFailureCode.SMILES_PARSE_FAILED,
            StructureValidationStatus.INVALID,
        ),
        (
            StructureAssessmentOutcome.AMBIGUOUS,
            StructureFailureCode.STEREOCHEMISTRY_UNSPECIFIED,
            StructureValidationStatus.AMBIGUOUS,
        ),
        (
            StructureAssessmentOutcome.UNSUPPORTED,
            StructureFailureCode.STRUCTURE_FEATURE_UNSUPPORTED,
            StructureValidationStatus.INVALID,
        ),
        (
            StructureAssessmentOutcome.BUDGET_EXCEEDED,
            StructureFailureCode.STRUCTURE_LIMIT_EXCEEDED,
            StructureValidationStatus.INVALID,
        ),
        (
            StructureAssessmentOutcome.FAILED,
            StructureFailureCode.CHEMISTRY_INTERNAL_FAILURE,
            StructureValidationStatus.INVALID,
        ),
    ],
)
def test_every_non_valid_result_bridges_fail_closed(
    outcome: NonValidOutcome,
    code: StructureFailureCode,
    expected_status: StructureValidationStatus,
) -> None:
    snapshot = make_snapshot("C1CC")
    result = make_non_valid(snapshot, outcome=outcome, code=code)
    bridged = StructureAssessment.from_result(result)
    readiness = validate_generation_readiness(snapshot, result)

    assert bridged.status is expected_status
    assert readiness.can_generate is False
    assert {finding.code for finding in readiness.findings} == {"STRUCTURE_INVALID"}


def test_rendered_png_validates_secret_bytes_hash_header_and_source() -> None:
    snapshot = make_snapshot("CCO")
    valid = make_valid(snapshot)
    buffer = BytesIO()
    Image.new("RGB", (600, 400), "white").save(buffer, format="PNG")
    content = buffer.getvalue()
    rendered = RenderedPng(
        case_id=valid.case_id,
        snapshot_id=valid.snapshot_id,
        source_reference=valid.source_reference,
        structure_key_sha256=valid.structure_key_sha256,
        canonical_sha256=valid.canonical_sha256,
        png_bytes=SecretBytes(content),
        png_sha256=hashlib.sha256(content).hexdigest(),
        width=600,
        height=400,
    )

    assert rendered.png_bytes.get_secret_value() == content
    assert content.hex() not in repr(rendered)
    assert "png_bytes" not in repr(rendered)

    tampered = rendered.model_dump(mode="python")
    tampered["width"] = 599
    with pytest.raises(ValidationError):
        RenderedPng.model_validate(tampered)

    for malformed in (
        content + b"trailing",
        content[:29],
        corrupt_png_idat_with_valid_chunk_crc(content),
    ):
        malformed_payload = rendered.model_dump(mode="python")
        malformed_payload["png_bytes"] = malformed
        malformed_payload["png_sha256"] = hashlib.sha256(malformed).hexdigest()
        with pytest.raises(ValidationError):
            RenderedPng.model_validate(malformed_payload)


def test_depiction_failure_cannot_carry_partial_png() -> None:
    valid = make_valid(make_snapshot("CCO"))
    failure = DepictionFailure(
        case_id=valid.case_id,
        snapshot_id=valid.snapshot_id,
        source_reference=valid.source_reference,
        structure_key_sha256=valid.structure_key_sha256,
        canonical_sha256=valid.canonical_sha256,
        code=DepictionFailureCode.DEPICTION_FAILED,
    )

    with pytest.raises(ValidationError):
        DepictionFailure.model_validate(
            {**failure.model_dump(mode="python"), "png_bytes": b"partial"}
        )
