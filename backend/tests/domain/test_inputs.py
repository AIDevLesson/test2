from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from patentpilot.domain import (
    InputFieldReference,
    InputSnapshot,
    PerformanceDatum,
    PerformanceMetric,
    Provenance,
    ProvenanceStatus,
    StructureInput,
    UserInventionInput,
    UserPerformanceDatum,
    VerifiedSourceReference,
    validate_generation_readiness,
)
from patentpilot.domain.base import value_sha256
from pydantic import ValidationError

CASE_ID = UUID("00000000-0000-0000-0000-000000000301")
SNAPSHOT_ID = UUID("00000000-0000-0000-0000-000000000302")


def test_partial_case_can_be_snapshotted_but_generation_is_blocked() -> None:
    snapshot = InputSnapshot.from_user_input(
        case_id=CASE_ID,
        case_version=1,
        snapshot_id=SNAPSHOT_ID,
        created_at=datetime(2099, 1, 1, tzinfo=UTC),
        user_input=UserInventionInput(),
    )

    readiness = validate_generation_readiness(snapshot)

    assert readiness.can_generate is False
    assert {finding.code for finding in readiness.findings} == {
        "REQUIRED_INPUT_MISSING",
        "INVENTIVE_FEATURE_REQUIRED",
    }
    assert snapshot.inputs.background.provenance.status is ProvenanceStatus.MISSING_INPUT


def test_public_input_rejects_unknown_fields_blank_text_and_oversize() -> None:
    with pytest.raises(ValidationError):
        UserInventionInput.model_validate({"jurisdiction": "US"})
    with pytest.raises(ValidationError):
        UserInventionInput(technical_field="   ")
    with pytest.raises(ValidationError):
        UserInventionInput(invention_idea="x" * 20_001)
    with pytest.raises(ValidationError):
        UserInventionInput.model_validate({"structure": {"smiles": "C", "status": "valid"}})


@pytest.mark.parametrize(
    ("field_name", "unsafe_value"),
    [
        ("jurisdiction", "US"),
        ("document_language", "en"),
        ("strategy", "broadest_scope"),
        ("prior_art_status", "searched"),
    ],
)
def test_snapshot_rejects_values_outside_the_approved_mvp(
    snapshot_factory: Callable[..., InputSnapshot],
    field_name: str,
    unsafe_value: str,
) -> None:
    snapshot = snapshot_factory()
    payload = snapshot.model_dump(mode="python")
    payload[field_name] = unsafe_value

    with pytest.raises(ValidationError):
        InputSnapshot.model_validate(payload)


def test_snapshot_is_deeply_immutable_and_references_current_values(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory(inventive_features=("합성 특징 A", "합성 특징 B"))

    assert isinstance(snapshot.inputs.inventive_features.value, tuple)
    assert all(snapshot.reference_is_current(item) for item in snapshot.input_references())
    with pytest.raises(ValidationError):
        snapshot.case_version = 2  # type: ignore[misc]
    with pytest.raises(ValidationError):
        snapshot.inputs.inventive_features.value = ("변조",)  # type: ignore[misc]


def test_snapshot_json_round_trip_revalidates_identity_and_digests(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory()

    restored = InputSnapshot.model_validate_json(snapshot.model_dump_json())

    assert restored == snapshot


def test_user_patent_identifier_remains_user_confirmed(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory(background="SYNTHETIC KR 10-0000-0000000 입력")
    provenance = snapshot.inputs.background.provenance

    assert provenance.status is ProvenanceStatus.USER_CONFIRMED
    assert isinstance(provenance.source_references[0], InputFieldReference)
    with pytest.raises(ValidationError):
        Provenance(
            status=ProvenanceStatus.SOURCE_GROUNDED,
            source_references=provenance.source_references,
        )


def test_source_grounded_requires_a_verified_source_reference() -> None:
    verified_reference = VerifiedSourceReference(
        case_id=CASE_ID,
        source_record_id=UUID("00000000-0000-0000-0000-000000000303"),
        locator_sha256=value_sha256("synthetic-public-source"),
    )
    provenance = Provenance(
        status=ProvenanceStatus.SOURCE_GROUNDED,
        source_references=(verified_reference,),
    )

    assert provenance.status is ProvenanceStatus.SOURCE_GROUNDED
    assert provenance.has_terminal_support(CASE_ID, SNAPSHOT_ID) is False
    assert provenance.has_terminal_support(
        CASE_ID,
        SNAPSHOT_ID,
        verified_source_resolver=lambda reference: reference == verified_reference,
    )

    stale_reference = VerifiedSourceReference(
        case_id=CASE_ID,
        source_record_id=verified_reference.source_record_id,
        locator_sha256="0" * 64,
    )
    stale = Provenance(
        status=ProvenanceStatus.SOURCE_GROUNDED,
        source_references=(stale_reference,),
    )
    assert not stale.has_terminal_support(
        CASE_ID,
        SNAPSHOT_ID,
        verified_source_resolver=lambda reference: reference == verified_reference,
    )


def test_provenance_status_and_reference_combinations_are_fail_closed(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory()
    reference = snapshot.inputs.solution.provenance.source_references[0]

    with pytest.raises(ValidationError):
        Provenance(status=ProvenanceStatus.USER_CONFIRMED)
    with pytest.raises(ValidationError):
        Provenance(
            status=ProvenanceStatus.MISSING_INPUT,
            source_references=(reference,),
        )

    model_suggested = Provenance(status=ProvenanceStatus.MODEL_SUGGESTED)
    needs_review = Provenance(
        status=ProvenanceStatus.NEEDS_REVIEW,
        source_references=(reference,),
    )
    assert model_suggested.has_terminal_support(snapshot.case_id, snapshot.snapshot_id) is False
    assert needs_review.has_terminal_support(snapshot.case_id, snapshot.snapshot_id) is False
    assert not snapshot.inputs.solution.provenance.has_terminal_support(
        snapshot.case_id, snapshot.snapshot_id
    )
    assert snapshot.inputs.solution.provenance.has_terminal_support(
        snapshot.case_id,
        snapshot.snapshot_id,
        input_reference_resolver=snapshot.reference_is_current,
    )


def test_provenance_reference_kinds_are_status_exclusive(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory()
    input_reference = snapshot.inputs.solution.provenance.source_references[0]
    verified_reference = VerifiedSourceReference(
        case_id=snapshot.case_id,
        source_record_id=UUID(int=7777),
        locator_sha256=value_sha256("synthetic-source-locator"),
    )

    for status in (ProvenanceStatus.USER_CONFIRMED, ProvenanceStatus.SOURCE_GROUNDED):
        with pytest.raises(ValidationError):
            Provenance(
                status=status,
                source_references=(input_reference, verified_reference),
            )
    with pytest.raises(ValidationError):
        Provenance(
            status=ProvenanceStatus.MODEL_SUGGESTED,
            source_references=(input_reference,),
        )
    with pytest.raises(ValidationError):
        Provenance(
            status=ProvenanceStatus.NEEDS_REVIEW,
            source_references=(input_reference, verified_reference),
        )


def test_performance_value_unit_and_conditions_are_preserved(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    datum = UserPerformanceDatum(
        metric=PerformanceMetric.EFFICIENCY,
        value=Decimal("12.30"),
        unit="%",
        sample_label="SYNTHETIC-SAMPLE",
        measurement_conditions="명시적 합성 조건",
    )
    snapshot = snapshot_factory(performance_data=(datum,))
    stored = snapshot.inputs.performance_data.value

    assert stored is not None
    assert stored[0].value == Decimal("12.30")
    assert stored[0].unit == "%"
    assert stored[0].measurement_conditions == "명시적 합성 조건"


def test_structure_input_contains_no_trusted_assessment_field() -> None:
    assert set(StructureInput.model_fields) == {"smiles"}
    with pytest.raises(ValidationError):
        StructureInput.model_validate({"smiles": "C", "validation_state": "valid"})


def test_snapshot_reference_digest_detects_tampering(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory()
    reference = snapshot.inputs.solution.provenance.source_references[0]
    assert isinstance(reference, InputFieldReference)
    payload = reference.model_dump(mode="python")
    payload["value_sha256"] = "0" * 64
    tampered = InputFieldReference.model_validate(payload)

    assert snapshot.reference_is_current(tampered) is False


def test_snapshot_rejects_dangling_or_overdeep_input_reference_path(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory()
    payload: dict[str, Any] = snapshot.model_dump(mode="python")
    references = payload["inputs"]["solution"]["provenance"]["source_references"]
    references[0]["field_path"] = "/solution/x/y"

    with pytest.raises(ValidationError):
        InputSnapshot.model_validate(payload)


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "additional", "digest"])
def test_snapshot_requires_exact_canonical_collection_references(
    snapshot_factory: Callable[..., InputSnapshot],
    mutation: str,
) -> None:
    snapshot = snapshot_factory(inventive_features=("합성 특징 A", "합성 특징 B"))
    payload: dict[str, Any] = snapshot.model_dump(mode="python")
    provenance = payload["inputs"]["inventive_features"]["provenance"]
    references = tuple(provenance["source_references"])

    if mutation == "missing":
        provenance["source_references"] = references[:-1]
    elif mutation == "duplicate":
        provenance["source_references"] = (*references, references[0])
    elif mutation == "additional":
        extra = dict(references[-1])
        extra["field_path"] = "/inventive_features/2"
        extra["value_sha256"] = value_sha256("합성 특징 C")
        provenance["source_references"] = (*references, extra)
    else:
        changed = dict(references[0])
        changed["value_sha256"] = "0" * 64
        provenance["source_references"] = (changed, *references[1:])

    with pytest.raises(ValidationError):
        InputSnapshot.model_validate(payload)


def test_snapshot_requires_exactly_one_canonical_scalar_reference(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory()
    payload: dict[str, Any] = snapshot.model_dump(mode="python")
    provenance = payload["inputs"]["solution"]["provenance"]
    references = tuple(provenance["source_references"])
    provenance["source_references"] = (*references, references[0])

    with pytest.raises(ValidationError):
        InputSnapshot.model_validate(payload)


def test_user_confirmed_terminal_support_requires_current_snapshot_resolver(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory()
    provenance = snapshot.inputs.solution.provenance

    assert not provenance.has_terminal_support(snapshot.case_id, snapshot.snapshot_id)
    assert provenance.has_terminal_support(
        snapshot.case_id,
        snapshot.snapshot_id,
        input_reference_resolver=snapshot.reference_is_current,
    )
    assert not provenance.has_terminal_support(
        snapshot.case_id,
        snapshot.snapshot_id,
        input_reference_resolver=lambda _reference: False,
    )


def test_validated_copy_cannot_bypass_snapshot_invariants(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory()

    with pytest.raises(TypeError):
        snapshot.model_copy(update={"jurisdiction": "US"})


def test_oversize_feature_decimal_and_validation_error_input_are_rejected() -> None:
    sentinel = "SYNTHETIC-CONFIDENTIAL-SENTINEL"

    with pytest.raises(ValidationError) as text_error:
        UserInventionInput(inventive_features=(sentinel + "x" * 20_000,))
    with pytest.raises(ValidationError):
        UserPerformanceDatum(
            metric=PerformanceMetric.EFFICIENCY,
            value=Decimal("1e1000"),
            unit="%",
        )

    assert sentinel not in str(text_error.value)


@pytest.mark.parametrize("invalid_value", [" ", "x" * 20_001])
def test_restored_snapshot_revalidates_internal_text_constraints(
    snapshot_factory: Callable[..., InputSnapshot],
    invalid_value: str,
) -> None:
    snapshot = snapshot_factory()
    payload: dict[str, Any] = snapshot.model_dump(mode="python")
    payload["inputs"]["technical_field"]["value"] = invalid_value
    payload["inputs"]["technical_field"]["provenance"]["source_references"][0]["value_sha256"] = (
        value_sha256(invalid_value)
    )

    with pytest.raises(ValidationError):
        InputSnapshot.model_validate(payload)


def test_restored_snapshot_rejects_blank_performance_unit(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12"),
                unit="%",
            ),
        )
    )
    payload: dict[str, Any] = snapshot.model_dump(mode="python")
    raw_datum = payload["inputs"]["performance_data"]["value"][0]
    raw_datum["unit"] = " "
    payload["inputs"]["performance_data"]["provenance"]["source_references"][0]["value_sha256"] = (
        value_sha256(raw_datum)
    )

    with pytest.raises(ValidationError):
        InputSnapshot.model_validate(payload)


def test_noncanonical_index_alias_is_not_current_terminal_support(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    snapshot = snapshot_factory(inventive_features=("합성 특징 A",))
    canonical = snapshot.inputs.inventive_features.provenance.source_references[0]
    assert isinstance(canonical, InputFieldReference)
    alias_payload = canonical.model_dump(mode="python")
    alias_payload["field_path"] = "/inventive_features/00"
    alias = InputFieldReference.model_validate(alias_payload)
    provenance = Provenance(
        status=ProvenanceStatus.USER_CONFIRMED,
        source_references=(alias,),
    )

    assert alias not in snapshot.input_references()
    assert not snapshot.reference_is_current(alias)
    assert not provenance.has_terminal_support(
        snapshot.case_id,
        snapshot.snapshot_id,
        input_reference_resolver=snapshot.reference_is_current,
    )


def test_restored_snapshot_rejects_duplicate_performance_datum_ids(
    snapshot_factory: Callable[..., InputSnapshot],
) -> None:
    datum = UserPerformanceDatum(
        metric=PerformanceMetric.EFFICIENCY,
        value=Decimal("12"),
        unit="%",
    )
    snapshot = snapshot_factory(performance_data=(datum, datum))
    payload: dict[str, Any] = snapshot.model_dump(mode="python")
    values = payload["inputs"]["performance_data"]["value"]
    values[1]["datum_id"] = values[0]["datum_id"]
    restored = PerformanceDatum.model_validate(values[1])
    references = payload["inputs"]["performance_data"]["provenance"]["source_references"]
    references[1]["value_sha256"] = value_sha256(restored.model_dump(mode="json"))

    with pytest.raises(ValidationError):
        InputSnapshot.model_validate(payload)


@pytest.mark.parametrize("invalid_version", [True, "1", 1.0])
def test_snapshot_case_version_is_a_strict_positive_integer(
    snapshot_factory: Callable[..., InputSnapshot],
    invalid_version: object,
) -> None:
    payload: dict[str, Any] = snapshot_factory().model_dump(mode="python")
    payload["case_version"] = invalid_version

    with pytest.raises(ValidationError):
        InputSnapshot.model_validate(payload)


@pytest.mark.parametrize(
    "invisible",
    [
        "\u200b",
        "\u034f",
        "\ufe00",
        "\u180b",
        "\u17b4",
        "\u3164",
        "\u115f",
        "\u1160",
        "\uffa0",
        "\u2065",
        "\ufff0",
        "\U000e0002",
        "\U000e0080",
        "\U000e01f0",
    ],
)
def test_user_text_rejects_invisible_and_default_ignorable_characters(
    invisible: str,
) -> None:
    with pytest.raises(ValidationError):
        UserInventionInput(technical_field=invisible)
    with pytest.raises(ValidationError):
        UserInventionInput(technical_field=f"합성{invisible}기술")


def test_numeric_performance_labels_and_symbol_conditions_are_preserved() -> None:
    numeric = UserPerformanceDatum(
        metric=PerformanceMetric.EFFICIENCY,
        value=Decimal("12"),
        unit="%",
        sample_label="001",
        measurement_conditions="12",
    )
    symbolic = UserPerformanceDatum(
        metric=PerformanceMetric.EFFICIENCY,
        value=Decimal("12"),
        unit="%",
        measurement_conditions="25 ℃",
    )

    assert numeric.sample_label == "001"
    assert numeric.measurement_conditions == "12"
    assert symbolic.measurement_conditions == "25 ℃"


@pytest.mark.parametrize(
    ("metric", "unit"),
    [
        (PerformanceMetric.COLOR_COORDINATE_X, "V"),
        (PerformanceMetric.COLOR_COORDINATE_Y, "%"),
        (PerformanceMetric.NMR, "mHz"),
        (PerformanceMetric.NMR, "mhz"),
    ],
)
def test_performance_units_are_metric_specific_and_case_sensitive(
    metric: PerformanceMetric,
    unit: str,
) -> None:
    with pytest.raises(ValidationError):
        UserPerformanceDatum(metric=metric, value=Decimal("1"), unit=unit)
