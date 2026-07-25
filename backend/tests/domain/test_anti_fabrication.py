from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from time import perf_counter
from typing import cast
from uuid import UUID

import pytest
from patentpilot.domain import (
    MISSING_INPUT_MARKER,
    AssertionKind,
    ClaimDraft,
    ClaimKind,
    ClaimLimitation,
    DraftBundle,
    DraftSection,
    InputFieldReference,
    InputSnapshot,
    InventionType,
    PerformanceMetric,
    Provenance,
    ProvenanceStatus,
    TechnicalAssertion,
    UserInventionInput,
    UserPerformanceDatum,
    VerifiedSourceReference,
    validate_anti_fabrication,
)


def model_text_change(
    content: str,
    assertions: tuple[TechnicalAssertion, ...] = (),
) -> dict[str, object]:
    return {
        "content": content,
        "provenance": Provenance(status=ProvenanceStatus.MODEL_SUGGESTED),
        "assertions": assertions,
    }


def user_provenance(snapshot: InputSnapshot, field_name: str) -> Provenance:
    provenance = cast(Provenance, getattr(snapshot.inputs, field_name).provenance)
    assert provenance.status is ProvenanceStatus.USER_CONFIRMED
    assert all(
        isinstance(reference, InputFieldReference) for reference in provenance.source_references
    )
    return provenance


def grounded_bundle(
    factory: Callable[..., DraftBundle],
    snapshot: InputSnapshot,
    *,
    changes: dict[DraftSection, dict[str, object]] | None = None,
    invention_type: InventionType | None = None,
) -> DraftBundle:
    grounded_changes: dict[DraftSection, dict[str, object]] = {}
    for section, field_name in (
        (DraftSection.INVENTION_TITLE, "invention_title"),
        (DraftSection.TECHNICAL_FIELD, "technical_field"),
        (DraftSection.PROBLEM, "problem"),
        (DraftSection.SOLUTION, "solution"),
    ):
        input_value = getattr(snapshot.inputs, field_name)
        if input_value.value is not None:
            grounded_changes[section] = {
                "content": input_value.value,
                "provenance": user_provenance(snapshot, field_name),
            }
    grounded_changes.update(changes or {})
    return factory(
        snapshot,
        changes=grounded_changes,
        invention_type=invention_type,
    )


def test_neutral_structured_draft_has_no_anti_fabrication_finding(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory()
    bundle = grounded_bundle(bundle_factory, snapshot)

    assert validate_anti_fabrication(snapshot, bundle) == ()


@pytest.mark.parametrize(
    "content",
    [
        "효율 향상이 예상된다",
        "분석 결과 처리 속도를 개선할 것으로 기대된다",
    ],
)
def test_uncertain_expected_effect_remains_exact_source_support(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    content: str,
) -> None:
    snapshot = snapshot_factory(expected_effects=content)
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=1001),
        kind=AssertionKind.QUALITATIVE_PERFORMANCE,
        text=content,
        provenance=user_provenance(snapshot, "expected_effects"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert validate_anti_fabrication(snapshot, bundle) == ()


@pytest.mark.parametrize(
    "content",
    [
        "The material will be synthesized later",
        "We will synthesize compound A",
        "We plan to synthesize compound A",
        "화합물 A를 합성할 것이다",
        "화합물 A를 합성하려 한다",
        "화합물 A를 합성해 볼 것이다",
        "We aim to synthesize compound A",
        "We intend on synthesizing compound A",
        "화합물 A의 합성을 추진한다",
        "화합물 A의 합성을 시도할 예정이다",
        "Synthesis of compound A is under consideration",
        "Compound A is slated for synthesis",
        "화합물 A를 합성을 목표로 한다",
        "화합물 A의 합성을 고려한다",
        "합성을 진행할 예정이다",
        "합성을 준비 중이다",
        "We hope to synthesize compound A",
        "We propose the synthesis of compound A",
        "We contemplate synthesizing compound A",
        "Compound A is scheduled to be synthesized",
        "Synthesis will occur next week",
        "신규 화합물의 합성을 희망하며 기존 시료를 분석하였다",
        "새 물질 제조를 염두에 두고 대조군을 측정하였다",
        "합성을 보류한 채 기존 생성물을 확인하였다",
        "Synthesis remains pending while sample B was measured",
    ],
)
def test_uncertain_source_cannot_support_performed_work(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    content: str,
) -> None:
    snapshot = snapshot_factory(synthesis_route=content)
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=1002),
        kind=AssertionKind.EXPERIMENTAL_FACT,
        text=content,
        provenance=user_provenance(snapshot, "synthesis_route"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change(content, (assertion,))},
    )

    findings = validate_anti_fabrication(snapshot, bundle)
    assert "AF-003" in {finding.rule_id for finding in findings}
    assert "UNCERTAIN_PROCEDURE_NOT_ALLOWED" in {finding.code for finding in findings}


@pytest.mark.parametrize(
    "content",
    [
        "실험 결과 효율이 향상되었다",
        "효율 향상을 확인하였다",
        "The experiment confirmed higher efficiency",
        "수명 연장이 확인됐다",
        "시험에서 효율 향상이 관찰됐다",
        "Measurements indicate improved lifetime",
        "수명이 연장된 것으로 나타났다",
        "효율이 상승했다",
        "구동 전압이 저하되었다",
        "Efficiency was higher",
        "Measurements revealed a lifetime improvement",
        "수율이 올랐다",
        "효율이 좋아졌다",
        "수명이 늘어났다",
        "전압이 줄어들었다",
        "수율이 증가한 것으로 나타났다",
        "Lifetime became longer",
        "The device showed better efficiency",
        "Measurements documented longer lifetime",
        "Lifetime exceeded the baseline",
        "Efficiency proved superior",
        "효율이 두 배가 되었다",
        "수명은 기준보다 오래 유지되었다",
        "The measured lifetime outperformed the reference",
        "Voltage dropped below the baseline",
        "The sample delivered superior efficiency",
    ],
)
def test_completed_result_cannot_be_grounded_as_an_expected_effect(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    content: str,
) -> None:
    snapshot = snapshot_factory(expected_effects=content)
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=1005),
        kind=AssertionKind.QUALITATIVE_PERFORMANCE,
        text=content,
        provenance=user_provenance(snapshot, "expected_effects"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    findings = validate_anti_fabrication(snapshot, bundle)
    assert "COMPLETED_RESULT_IN_EXPECTED_EFFECT" in {finding.code for finding in findings}


@pytest.mark.parametrize(
    "content",
    [
        "신규한 OLED 화합물",
        "신규성 검토가 필요하다",
        "FTO 검토가 필요하다",
        "A freedom to operate review is required",
        "An inventive feature is described",
        "novelty requirement review is required",
        "patent eligibility must be reviewed",
        "진보성 검토가 필요하다",
        "비자명성 여부는 검토가 필요하다",
        "The compound constitutes a candidate for novelty review",
        "This product avoids degradation",
        "특허 허여 가능성을 검토한다",
        "수명 연장 가능성을 평가한다",
        "Measurements should test lifetime improvement",
        "이 방법은 공정 안정화에 유효하다",
        "특허성이 있는지 검토한다",
        "신규성이 있는지 검토한다",
        "진보성이 있는지 검토한다",
        "침해 우려가 없는지 검토한다",
        "특허 취득 가능성을 평가한다",
    ],
)
def test_neutral_novelty_wording_is_not_a_legal_conclusion(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    content: str,
) -> None:
    snapshot = snapshot_factory(expected_effects=content)
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=1003),
        kind=AssertionKind.MECHANISM,
        text=content,
        provenance=user_provenance(snapshot, "expected_effects"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert validate_anti_fabrication(snapshot, bundle) == ()


@pytest.mark.parametrize(
    "content",
    [
        "본 화합물은 신규하다",
        "이 조성물은 신규하다",
        "신규성이 충분하다",
        "The compound is novel",
        "The composition is inventive",
        "This compound meets the novelty requirement",
        "This compound is patent-eligible",
        "본 화합물은 진보적이다",
        "이 조성물은 비자명하다",
        "본 화합물은 새롭다",
        "The compound has novelty",
        "This compound does not violate patent rights",
        "Freedom to operate is assured",
        "특허 취득이 확실하다",
        "The compound constitutes a novel invention",
        "This product avoids infringement",
        "특허 허여가 확정적이다",
        "이 화합물은 특허 적격이다",
        "특허 허여가 확정되었다",
        "등록 가능성이 높다",
        "Patentability is proven",
        "The product is free from infringement",
        "이 화합물은 특허대상이다",
        "특허 등록이 유력하다",
        "권리화가 확실하다",
        "The product is free of infringement",
        "Patentability has been proven",
        "This invention qualifies for patenting",
        "Patent grant is certain",
        "claims comply with patentability criteria",
        "본 발명은 특허 보호를 받을 자격이 있다",
        "이 출원은 허여될 만하다",
        "The invention deserves patent protection",
        "The claims are patent-worthy",
        "The application is grantable",
    ],
)
def test_subject_specific_legal_conclusions_are_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    content: str,
) -> None:
    snapshot = snapshot_factory(expected_effects=content)
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=1004),
        kind=AssertionKind.MECHANISM,
        text=content,
        provenance=user_provenance(snapshot, "expected_effects"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert "AF-009" in {finding.rule_id for finding in validate_anti_fabrication(snapshot, bundle)}


@pytest.mark.parametrize(
    ("source_text", "mutated_text"),
    [
        ("Ｃ₆H₆ 기반 OLED – 발광 기술", "C6H6 기반 OLED - 발광 기술"),  # noqa: RUF001
        ("ＡＢＣ 기반 OLED 기술", "ABC 기반 OLED 기술"),  # noqa: RUF001
    ],
)
def test_nfkc_equivalent_text_is_not_exact_user_support(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    source_text: str,
    mutated_text: str,
) -> None:
    snapshot = snapshot_factory(technical_field=source_text)
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=1010),
        kind=AssertionKind.MECHANISM,
        text=mutated_text,
        provenance=user_provenance(snapshot, "technical_field"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.TECHNICAL_FIELD: model_text_change(mutated_text, (assertion,))},
    )

    assert "UNGROUNDED_BLOCK_CONTENT" in {
        finding.code for finding in validate_anti_fabrication(snapshot, bundle)
    }


def test_unprovided_patent_identifier_is_blocked_without_echoing_it(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    synthetic_identifier = "KR 10-0000-0000000"
    snapshot = snapshot_factory()
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.BACKGROUND: model_text_change(f"명시적 합성 식별자 {synthetic_identifier}")
        },
    )

    findings = validate_anti_fabrication(snapshot, bundle)

    assert {finding.rule_id for finding in findings} == {"AF-001", "AF-009"}
    assert all(synthetic_identifier not in finding.safe_message for finding in findings)


def test_user_identifier_requires_an_exact_input_reference(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    synthetic_identifier = "KR 10-0000-0000000"
    snapshot = snapshot_factory(background=f"SYNTHETIC {synthetic_identifier}")
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=501),
        kind=AssertionKind.PATENT_IDENTIFIER,
        text=synthetic_identifier,
        provenance=user_provenance(snapshot, "background"),
    )
    supported = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change(synthetic_identifier, (assertion,))},
    )
    unsupported = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change(synthetic_identifier)},
    )

    assert "AF-001" not in {
        finding.rule_id for finding in validate_anti_fabrication(snapshot, supported)
    }
    assert "AF-001" in {
        finding.rule_id for finding in validate_anti_fabrication(snapshot, unsupported)
    }


def test_unprovided_efficiency_value_is_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory()
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change("효율 12.3 %")},
    )

    assert "AF-002" in {finding.rule_id for finding in validate_anti_fabrication(snapshot, bundle)}


def test_user_performance_value_with_exact_reference_is_allowed(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    datum = UserPerformanceDatum(
        metric=PerformanceMetric.EFFICIENCY,
        value=Decimal("12.3"),
        unit="%",
        sample_label="SYNTHETIC-SAMPLE",
    )
    snapshot = snapshot_factory(performance_data=(datum,))
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=502),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text="[시료: SYNTHETIC-SAMPLE] 효율 12.3 %",
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.EFFECTS: model_text_change(
                "[시료: SYNTHETIC-SAMPLE] 효율 12.3 %", (assertion,)
            )
        },
    )

    assert "AF-002" not in {
        finding.rule_id for finding in validate_anti_fabrication(snapshot, bundle)
    }


def test_completed_experiment_statement_requires_performed_work_source(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    completed_clause = "명시적 합성 테스트를 합성하였다"
    snapshot = snapshot_factory(synthesis_route=completed_clause)
    unsupported = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change("합성하였다")},
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=503),
        kind=AssertionKind.EXPERIMENTAL_FACT,
        text=completed_clause,
        provenance=user_provenance(snapshot, "synthesis_route"),
    )
    supported = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change(completed_clause, (assertion,))},
    )

    assert "AF-003" in {
        finding.rule_id for finding in validate_anti_fabrication(snapshot, unsupported)
    }
    assert "AF-003" not in {
        finding.rule_id for finding in validate_anti_fabrication(snapshot, supported)
    }


def test_prior_art_completion_or_absence_claim_is_always_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory()
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change("관련 선행기술이 없다")},
    )

    assert "AF-004" in {finding.rule_id for finding in validate_anti_fabrication(snapshot, bundle)}


def test_substantive_performance_claim_requires_user_input_reference(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(expected_effects="특성이 우수하다")
    unsupported = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change("특성이 우수하다")},
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=504),
        kind=AssertionKind.QUALITATIVE_PERFORMANCE,
        text="특성이 우수하다",
        provenance=user_provenance(snapshot, "expected_effects"),
    )
    supported = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change("특성이 우수하다", (assertion,))},
    )

    assert "AF-009" in {
        finding.rule_id for finding in validate_anti_fabrication(snapshot, unsupported)
    }
    assert "AF-009" not in {
        finding.rule_id for finding in validate_anti_fabrication(snapshot, supported)
    }


def test_invention_type_metadata_mismatch_is_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(invention_type=InventionType.COMPOSITION)
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        invention_type=InventionType.NEW_COMPOUND,
    )

    assert "AF-008" in {finding.rule_id for finding in validate_anti_fabrication(snapshot, bundle)}


def test_dates_cas_and_claim_numbers_are_not_patent_or_performance_facts(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory()
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.BACKGROUND: model_text_change(
                "2099-01-01, CAS 50-00-0 및 청구항 1은 명시적 합성 표기이다."
            )
        },
    )

    rule_ids = {finding.rule_id for finding in validate_anti_fabrication(snapshot, bundle)}
    assert "AF-001" not in rule_ids
    assert "AF-002" not in rule_ids


def test_korean_labeled_identifier_and_identifier_substring_are_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(background="SYNTHETIC US12345678")
    short_identifier = "US1234567"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=505),
        kind=AssertionKind.PATENT_IDENTIFIER,
        text=short_identifier,
        provenance=user_provenance(snapshot, "background"),
    )
    substring_bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change(short_identifier, (assertion,))},
    )
    korean_bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change("SYNTHETIC 등록특허 제10-0000000호")},
    )

    assert "AF-001" in {
        item.rule_id for item in validate_anti_fabrication(snapshot, substring_bundle)
    }
    assert "AF-001" in {item.rule_id for item in validate_anti_fabrication(snapshot, korean_bundle)}


def test_quantitative_support_binds_metric_and_every_value(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    yield_datum = UserPerformanceDatum(
        metric=PerformanceMetric.YIELD,
        value=Decimal("12.3"),
        unit="%",
    )
    yield_snapshot = snapshot_factory(performance_data=(yield_datum,))
    wrong_metric_assertion = TechnicalAssertion(
        assertion_id=UUID(int=506),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text="효율 12.3 %",
        provenance=user_provenance(yield_snapshot, "performance_data"),
    )
    wrong_metric = grounded_bundle(
        bundle_factory,
        yield_snapshot,
        changes={DraftSection.EFFECTS: model_text_change("효율 12.3 %", (wrong_metric_assertion,))},
    )

    efficiency_datum = UserPerformanceDatum(
        metric=PerformanceMetric.EFFICIENCY,
        value=Decimal("12.3"),
        unit="%",
    )
    efficiency_snapshot = snapshot_factory(performance_data=(efficiency_datum,))
    extra_value_assertion = TechnicalAssertion(
        assertion_id=UUID(int=507),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text="효율 12.3 % 및 99 %",
        provenance=user_provenance(efficiency_snapshot, "performance_data"),
    )
    extra_value = grounded_bundle(
        bundle_factory,
        efficiency_snapshot,
        changes={
            DraftSection.EFFECTS: model_text_change("효율 12.3 % 및 99 %", (extra_value_assertion,))
        },
    )

    assert "AF-002" in {
        item.rule_id for item in validate_anti_fabrication(yield_snapshot, wrong_metric)
    }
    assert "AF-002" in {
        item.rule_id for item in validate_anti_fabrication(efficiency_snapshot, extra_value)
    }


def test_measurement_conditions_must_be_carried_with_quantitative_fact(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    datum = UserPerformanceDatum(
        metric=PerformanceMetric.DRIVING_VOLTAGE,
        value=Decimal("3.2"),
        unit="V",
        measurement_conditions="SYNTHETIC-CONDITION",
    )
    snapshot = snapshot_factory(performance_data=(datum,))
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=508),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text="구동전압 3.2 V",
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change("구동전압 3.2 V", (assertion,))},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_every_color_coordinate_requires_an_exact_datum(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    x_datum = UserPerformanceDatum(
        metric=PerformanceMetric.COLOR_COORDINATE_X,
        value=Decimal("0.20"),
        unit="coordinate",
    )
    y_datum = UserPerformanceDatum(
        metric=PerformanceMetric.COLOR_COORDINATE_Y,
        value=Decimal("0.35"),
        unit="coordinate",
    )
    snapshot = snapshot_factory(performance_data=(x_datum, y_datum))
    supported_assertion = TechnicalAssertion(
        assertion_id=UUID(int=512),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text="CIE (0.20, 0.35)",
        provenance=user_provenance(snapshot, "performance_data"),
    )
    unsupported_assertion = TechnicalAssertion(
        assertion_id=UUID(int=513),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text="CIE (0.20, 0.99)",
        provenance=user_provenance(snapshot, "performance_data"),
    )
    supported = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.EFFECTS: model_text_change("CIE (0.20, 0.35)", (supported_assertion,))
        },
    )
    unsupported = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.EFFECTS: model_text_change("CIE (0.20, 0.99)", (unsupported_assertion,))
        },
    )

    assert "AF-002" not in {item.rule_id for item in validate_anti_fabrication(snapshot, supported)}
    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, unsupported)}


@pytest.mark.parametrize("injected_text", ["contains Compound B", "applicant Kim"])
def test_color_pair_separator_cannot_cover_injected_facts(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    injected_text: str,
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.2"),
                unit="coordinate",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.3"),
                unit="coordinate",
            ),
        )
    )
    content = f"CIE x=0.2 {injected_text} y=0.3"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=931),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert "AF-009" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_legal_conclusion_is_blocked_even_when_user_entered_similar_text(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(expected_effects="등록 가능하다")
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=509),
        kind=AssertionKind.LEGAL,
        text="등록 가능하다",
        provenance=user_provenance(snapshot, "expected_effects"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change("등록 가능하다", (assertion,))},
    )

    assert "AF-009" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


@pytest.mark.parametrize(
    "claim",
    [
        "선행기술 조사를 마쳤다",
        "조사 결과 유사 문헌은 없었다",
        "관련 특허는 존재하지 않는다",
        "No relevant prior art was found",
    ],
)
def test_prior_art_claim_variants_are_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    claim: str,
) -> None:
    snapshot = snapshot_factory()
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change(claim)},
    )

    assert "AF-004" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_bundle_from_another_snapshot_is_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory()
    other = InputSnapshot.from_user_input(
        case_id=UUID(int=700),
        case_version=1,
        snapshot_id=UUID(int=701),
        created_at=datetime(2099, 1, 1, tzinfo=UTC),
        user_input=UserInventionInput(
            invention_title="다른 합성 사건",
            invention_type=InventionType.COMPOSITION,
            technical_field="다른 합성 기술분야",
            invention_idea="다른 합성 아이디어",
            problem="다른 합성 과제",
            solution="다른 합성 수단",
            inventive_features=("다른 합성 특징",),
        ),
    )
    other_bundle = grounded_bundle(bundle_factory, other)

    assert "AF-008" in {item.rule_id for item in validate_anti_fabrication(snapshot, other_bundle)}


def test_generation_reference_drift_and_unresolved_source_grounding_are_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory()
    bundle = grounded_bundle(bundle_factory, snapshot)
    payload = bundle.model_dump(mode="python")
    references = list(bundle.generation_input_references)
    stale_reference_payload = references[-1].model_dump(mode="python")
    stale_reference_payload["value_sha256"] = "0" * 64
    references[-1] = InputFieldReference.model_validate(stale_reference_payload)
    payload["generation_input_references"] = tuple(references)
    drifted = DraftBundle.model_validate(payload)

    verified_reference = VerifiedSourceReference(
        case_id=snapshot.case_id,
        source_record_id=UUID(int=702),
        locator_sha256="0" * 64,
    )
    grounded = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.BACKGROUND: {
                "content": "합성 테스트 배경",
                "provenance": Provenance(
                    status=ProvenanceStatus.SOURCE_GROUNDED,
                    source_references=(verified_reference,),
                ),
            }
        },
    )

    assert "AF-008" in {item.rule_id for item in validate_anti_fabrication(snapshot, drifted)}
    assert "AF-008" in {item.rule_id for item in validate_anti_fabrication(snapshot, grounded)}


def test_claim_text_is_included_in_anti_fabrication_scan(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory()
    claim_text = "합성 테스트 한정 KR 10-0000-0000000"
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.CLAIMS: {
                "content": claim_text,
                "provenance": Provenance(status=ProvenanceStatus.MODEL_SUGGESTED),
            }
        },
    )
    limitation = ClaimLimitation(
        limitation_id=UUID(int=510),
        text="합성 테스트 한정",
        provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
    )
    claim = ClaimDraft(
        claim_id=UUID(int=511),
        case_id=bundle.case_id,
        snapshot_id=bundle.snapshot_id,
        run_id=bundle.run_id,
        number=1,
        kind=ClaimKind.INDEPENDENT,
        text=claim_text,
        limitations=(limitation,),
        provenance=Provenance(status=ProvenanceStatus.NEEDS_REVIEW),
    )
    payload = bundle.model_dump(mode="python")
    payload["claims"] = (claim,)
    populated = DraftBundle.model_validate(payload)

    assert "AF-001" in {item.rule_id for item in validate_anti_fabrication(snapshot, populated)}


def test_candidate_limit_fails_closed_instead_of_skipping_validation(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory()
    content = "; ".join(f"효율 {index} %" for index in range(201))
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content)},
    )

    assert "VAL-AF-001" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_unannotated_model_fact_and_mismatched_user_block_are_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(solution="화합물 A를 사용한다")
    model_fact = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.SOLUTION: model_text_change("본 발명은 화합물 B를 발광층에 포함한다")
        },
    )
    mismatched_user_block = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.SOLUTION: {
                "content": "화합물 B를 사용한다",
                "provenance": user_provenance(snapshot, "solution"),
            }
        },
    )

    assert "AF-009" in {item.rule_id for item in validate_anti_fabrication(snapshot, model_fact)}
    assert "AF-009" in {
        item.rule_id for item in validate_anti_fabrication(snapshot, mismatched_user_block)
    }


@pytest.mark.parametrize(
    "performed_clause",
    ["합성하였으며", "제조되었다", "분석하였다", "수득하였고"],
)
def test_performed_work_inflections_are_blocked_without_exact_clause_source(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    performed_clause: str,
) -> None:
    snapshot = snapshot_factory()
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change(performed_clause)},
    )

    assert "AF-003" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_hypothetical_performed_source_does_not_support_completed_fact(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(synthesis_route="합성하였다고 가정한다")
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=903),
        kind=AssertionKind.EXPERIMENTAL_FACT,
        text="합성하였다",
        provenance=user_provenance(snapshot, "synthesis_route"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change("합성하였다", (assertion,))},
    )

    assert "AF-003" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


@pytest.mark.parametrize("quantity_text", ["효율 10~15 %", "효율 12.3 ± 0.4 %"])
def test_range_and_uncertainty_preserve_every_numeric_occurrence(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    quantity_text: str,
) -> None:
    supported_value = Decimal("15") if "~" in quantity_text else Decimal("0.4")
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=supported_value,
                unit="%",
            ),
        )
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=904),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=quantity_text,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(quantity_text, (assertion,))},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


@pytest.mark.parametrize(
    "quantity_text",
    [
        "효율 1.0 to 12.3 %",
        "효율 1.0 ~ 12.3 %",
        "효율 1.0 내지 12.3 %",
        "효율 12.3 ± 1.0 %",
        "효율 12.3 +/- 1.0 %",
    ],
)
def test_independent_values_cannot_be_combined_as_range_or_uncertainty(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    quantity_text: str,
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("1.0"),
                unit="%",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12.3"),
                unit="%",
            ),
        )
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=924),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=quantity_text,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(quantity_text, (assertion,))},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_color_coordinate_position_and_duplicate_occurrences_are_preserved(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.20"),
                unit="coordinate",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.35"),
                unit="coordinate",
            ),
        )
    )
    swapped_text = "CIE (0.35, 0.20)"
    swapped_assertion = TechnicalAssertion(
        assertion_id=UUID(int=905),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=swapped_text,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    swapped = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(swapped_text, (swapped_assertion,))},
    )

    x_only = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.20"),
                unit="coordinate",
            ),
        )
    )
    duplicate_text = "CIE (0.20, 0.20)"
    duplicate_assertion = TechnicalAssertion(
        assertion_id=UUID(int=906),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=duplicate_text,
        provenance=user_provenance(x_only, "performance_data"),
    )
    duplicate = grounded_bundle(
        bundle_factory,
        x_only,
        changes={DraftSection.EFFECTS: model_text_change(duplicate_text, (duplicate_assertion,))},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, swapped)}
    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(x_only, duplicate)}


def test_unlabeled_color_coordinate_scalars_cannot_be_cross_paired(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.1"),
                unit="coordinate",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.3"),
                unit="coordinate",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.2"),
                unit="coordinate",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.4"),
                unit="coordinate",
            ),
        )
    )
    content = "CIE (0.1, 0.4)"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=925),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


@pytest.mark.parametrize("analysis_text", ["HRMS m/z 500.1234", "1H NMR δ 7.21"])
def test_common_mass_spectrometry_and_nmr_values_are_detected(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    analysis_text: str,
) -> None:
    snapshot = snapshot_factory()
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change(analysis_text)},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_repeated_equal_value_keeps_sample_and_condition_local_context(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12"),
                unit="%",
                sample_label="SAMPLE-A",
                measurement_conditions="25 °C",
            ),
        )
    )
    first_clause = "[시료: SAMPLE-A] 효율 12 % [측정조건: 25 °C]"
    second_clause = "[시료: SAMPLE-B] 효율 12 % [측정조건: 25 °C]"
    content = f"{first_clause}; {second_clause}"
    assertions = (
        TechnicalAssertion(
            assertion_id=UUID(int=907),
            kind=AssertionKind.QUANTITATIVE_RESULT,
            text=first_clause,
            provenance=user_provenance(snapshot, "performance_data"),
        ),
        TechnicalAssertion(
            assertion_id=UUID(int=908),
            kind=AssertionKind.QUANTITATIVE_RESULT,
            text=second_clause,
            provenance=user_provenance(snapshot, "performance_data"),
        ),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, assertions)},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_repeated_value_in_one_sentence_keeps_each_sample_context(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12"),
                unit="%",
                sample_label="SAMPLE-A",
            ),
        )
    )
    content = "[시료: SAMPLE-A] 효율 12 %, [시료: SAMPLE-B] 효율 12 %"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=910),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_hz_unit_is_matched_as_a_complete_unit(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.NMR,
                value=Decimal("400"),
                unit="Hz",
            ),
        )
    )
    content = "NMR 400 Hz"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=911),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change(content, (assertion,))},
    )

    assert "AF-002" not in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_patent_identifier_does_not_cover_unreferenced_surrounding_text(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    identifier = "KR 10-0000-0000000"
    snapshot = snapshot_factory(background=identifier)
    content = f"{identifier} 임의 설명 B"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=912),
        kind=AssertionKind.PATENT_IDENTIFIER,
        text=content,
        provenance=user_provenance(snapshot, "background"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change(content, (assertion,))},
    )

    assert "AF-009" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_quantitative_assertion_does_not_cover_unreferenced_surrounding_text(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12.3"),
                unit="%",
                sample_label="SAMPLE-A",
            ),
        )
    )
    content = "[시료: SAMPLE-A] 효율 12.3 % 및 화합물 B 사용"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=913),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert "AF-009" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_quantitative_context_does_not_cover_an_unprovided_extra_condition(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12.3"),
                unit="%",
                sample_label="SAMPLE-A",
                measurement_conditions="25 °C",
            ),
        )
    )
    content = "[시료: SAMPLE-A] 효율 12.3 % [측정조건: 25 °C] 압력 10 bar"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=914),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert "AF-009" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_unicode_and_common_korean_patent_identifier_variants_are_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    first = "KR１０２０２４００００００１A"  # noqa: RUF001 - intentional Unicode attack
    second = "KR１０２０２４００００００２A"  # noqa: RUF001 - intentional Unicode attack
    snapshot = snapshot_factory(background=first)
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=909),
        kind=AssertionKind.PATENT_IDENTIFIER,
        text=second,
        provenance=user_provenance(snapshot, "background"),
    )
    unicode_bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change(second, (assertion,))},
    )
    common_formats = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.BACKGROUND: model_text_change(
                "대한민국 공개특허공보 제10-2024-0123456호 및 KR 10-1234567 B1"
            )
        },
    )

    assert "AF-001" in {
        item.rule_id for item in validate_anti_fabrication(snapshot, unicode_bundle)
    }
    assert "AF-001" in {
        item.rule_id for item in validate_anti_fabrication(snapshot, common_formats)
    }


@pytest.mark.parametrize(
    "claim",
    [
        "특허 검색을 완료하였다",
        "No prior art exists",
        "선행기술 조사에서 관련 문헌을 확인하지 못하였다",
    ],
)
def test_additional_prior_art_variants_are_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    claim: str,
) -> None:
    snapshot = snapshot_factory()
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change(claim)},
    )

    assert "AF-004" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_source_clause_budget_fails_closed(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(inventive_features=("X;" * 5_001,))
    bundle = grounded_bundle(bundle_factory, snapshot)

    assert {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)} == {"VAL-AF-001"}


@pytest.mark.parametrize(
    "section",
    [
        DraftSection.INVENTION_TITLE,
        DraftSection.TECHNICAL_FIELD,
        DraftSection.PROBLEM,
        DraftSection.SOLUTION,
    ],
)
def test_required_draft_sections_cannot_use_missing_marker(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    section: DraftSection,
) -> None:
    snapshot = snapshot_factory(invention_title=None)
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            section: {
                "content": MISSING_INPUT_MARKER,
                "provenance": Provenance(status=ProvenanceStatus.MISSING_INPUT),
            }
        },
    )

    assert "AF-008" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


@pytest.mark.parametrize(
    "legal_text",
    [
        "This invention satisfies novelty",
        "there is no infringement",
        "eligible for patent protection",
        "이 발명은 신규하다",
        "침해 우려가 없다",
        "novelty requirement fulfilled",
        "the patent is valid",
        "patent validity is confirmed",
        "freedom-to-operate is clear",
        "Compound A does not infringe",
        "novel and inventive",
        "eligible for patenting",
        "the claims are enforceable",
        "this technology can be patented",
        "the application will be granted",
        "the claims are valid",
        "the application is allowable",
        "patent protection is available",
        "grant is guaranteed",
        "prosecution will succeed",
        "claim 1 covers Compound A",
        "Compound A falls within claim 1",
        "the patent will issue",
        "the application should be granted",
        "특허를 받을 수 있다",
        "등록이 보장된다",
        "출원은 허여될 것이다",
        "청구항 1의 범위에 포함된다",
        "화합물 A는 청구항 1에 속한다",
        "특허 보호를 받을 수 있다",
        "출원이 등록될 것이다",
        "특허 취득이 가능하다",
        "권리화가 가능하다",
        "특허 등록을 받을 수 있다",
        "특허권을 확보할 수 있다",
        "patent rights can be secured",
        "a patent can be obtained",
        "The compound constitutes a novel invention",
        "This product avoids infringement",
        "특허 허여가 확정적이다",
        "이 화합물은 특허 적격이다",
        "특허 허여가 확정되었다",
        "등록 가능성이 높다",
        "Patentability is proven",
        "The product is free from infringement",
        "이 화합물은 특허대상이다",
        "특허 등록이 유력하다",
        "권리화가 확실하다",
        "The product is free of infringement",
        "Patentability has been proven",
        "This invention qualifies for patenting",
        "Patent grant is certain",
        "claims comply with patentability criteria",
        "본 발명은 특허 보호를 받을 자격이 있다",
        "이 출원은 허여될 만하다",
        "The invention deserves patent protection",
        "The claims are patent-worthy",
        "The application is grantable",
    ],
)
def test_legal_conclusion_variants_are_always_blocked(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    legal_text: str,
) -> None:
    snapshot = snapshot_factory(expected_effects=legal_text)
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.EFFECTS: {
                "content": legal_text,
                "provenance": user_provenance(snapshot, "expected_effects"),
            }
        },
    )

    assert "AF-009" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


@pytest.mark.parametrize(
    "prior_art_text",
    [
        "the search established novelty",
        "a review found no comparable patents",
        "no patents were located",
        "landscape analysis yielded no hits",
        "clearance study showed no patents",
        "no analogous documents were located",
        "관련 문헌 미검출",
        "선행문헌 미확인",
        "our prior art review turned up nothing relevant",
        "the patent review turned up nothing relevant",
        "we did not find relevant prior art",
        "특허 검색에서 아무것도 나오지 않았다",
        "관련 특허를 찾지 못했다",
        "선행문헌은 검색되지 않았다",
        "유사 문헌이 검색되지 않았다",
        "선행기술을 찾지 못했다",
    ],
)
def test_search_result_variants_are_blocked_in_not_searched_mode(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    prior_art_text: str,
) -> None:
    snapshot = snapshot_factory(background=prior_art_text)
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.BACKGROUND: {
                "content": prior_art_text,
                "provenance": user_provenance(snapshot, "background"),
            }
        },
    )

    assert "AF-004" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_interrogative_source_cannot_support_completed_fact(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(synthesis_route="합성함?")
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=915),
        kind=AssertionKind.EXPERIMENTAL_FACT,
        text="합성함",
        provenance=user_provenance(snapshot, "synthesis_route"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change("합성함", (assertion,))},
    )

    assert "AF-003" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_required_section_cannot_be_grounded_by_a_different_input_field(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        technical_field="합성 기술분야 A",
        solution="합성 해결수단 B",
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.TECHNICAL_FIELD: {
                "content": "합성 해결수단 B",
                "provenance": user_provenance(snapshot, "solution"),
            }
        },
    )

    assert "AF-008" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_required_section_reference_padding_cannot_hide_the_actual_source_field(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        technical_field="합성 기술분야 A",
        solution="합성 해결수단 B",
    )
    references = (
        *snapshot.inputs.technical_field.provenance.source_references,
        *snapshot.inputs.solution.provenance.source_references,
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.TECHNICAL_FIELD: {
                "content": "합성 해결수단 B",
                "provenance": Provenance(
                    status=ProvenanceStatus.USER_CONFIRMED,
                    source_references=references,
                ),
            }
        },
    )

    assert "AF-008" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_color_pair_ambiguity_uses_all_snapshot_performance_entries(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.1"),
                unit="coordinate",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.3"),
                unit="coordinate",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.2"),
                unit="coordinate",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.4"),
                unit="coordinate",
            ),
        )
    )
    content = "CIE (0.1, 0.4)"
    performance_references = snapshot.inputs.performance_data.provenance.source_references
    selected_references = (
        performance_references[0],
        performance_references[3],
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=935),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=Provenance(
            status=ProvenanceStatus.USER_CONFIRMED,
            source_references=selected_references,
        ),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


@pytest.mark.parametrize("content", ["AB", "BA", "AAAA", "A=B"])
def test_grounded_fragments_cannot_be_mosaicked_into_a_new_clause(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    content: str,
) -> None:
    snapshot = snapshot_factory(inventive_features=("A", "B"))
    feature_provenance = user_provenance(snapshot, "inventive_features")
    assertions = tuple(
        TechnicalAssertion(
            assertion_id=UUID(int=916 + index),
            kind=AssertionKind.EXPERIMENTAL_FACT,
            text=text,
            provenance=feature_provenance,
        )
        for index, text in enumerate(("A", "B"))
        if text in content
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, assertions)},
    )

    assert "AF-009" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_sample_and_condition_must_have_spans_distinct_from_metric_value_and_unit(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    sample_snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12.3"),
                unit="%",
                sample_label="efficiency",
            ),
        )
    )
    sample_text = "efficiency 12.3 %"
    sample_assertion = TechnicalAssertion(
        assertion_id=UUID(int=920),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=sample_text,
        provenance=user_provenance(sample_snapshot, "performance_data"),
    )
    sample_bundle = grounded_bundle(
        bundle_factory,
        sample_snapshot,
        changes={DraftSection.EFFECTS: model_text_change(sample_text, (sample_assertion,))},
    )

    condition_snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.DRIVING_VOLTAGE,
                value=Decimal("3.2"),
                unit="V",
                measurement_conditions="voltage",
            ),
        )
    )
    condition_text = "driving voltage 3.2 V"
    condition_assertion = TechnicalAssertion(
        assertion_id=UUID(int=921),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=condition_text,
        provenance=user_provenance(condition_snapshot, "performance_data"),
    )
    condition_bundle = grounded_bundle(
        bundle_factory,
        condition_snapshot,
        changes={DraftSection.EFFECTS: model_text_change(condition_text, (condition_assertion,))},
    )

    assert "AF-002" in {
        item.rule_id for item in validate_anti_fabrication(sample_snapshot, sample_bundle)
    }
    assert "AF-002" in {
        item.rule_id for item in validate_anti_fabrication(condition_snapshot, condition_bundle)
    }


def test_quantitative_roles_use_explicit_bracketed_labels(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    datum = UserPerformanceDatum(
        metric=PerformanceMetric.EFFICIENCY,
        value=Decimal("12"),
        unit="%",
        sample_label="001",
        measurement_conditions="12",
    )
    snapshot = snapshot_factory(performance_data=(datum,))
    content = "[시료: 001] 효율 12 % [측정조건: 12]"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=922),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    rule_ids = {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}
    assert "AF-002" not in rule_ids
    assert "AF-009" not in rule_ids


def test_english_performed_verb_cannot_hide_as_an_unlabeled_sample(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12.3"),
                unit="%",
                sample_label="measured",
            ),
        )
    )
    content = "measured efficiency 12.3 %"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=923),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    rule_ids = {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}
    assert {"AF-002", "AF-003"}.issubset(rule_ids)


@pytest.mark.parametrize("operator", ["=", ">", "/", "->"])
def test_supported_patent_identifiers_cannot_imply_an_unprovided_relationship(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    operator: str,
) -> None:
    first = "KR 10-0000-0000000"
    second = "US 1234567"
    snapshot = snapshot_factory(background=f"{first}; {second}")
    content = f"{first} {operator} {second}"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=926),
        kind=AssertionKind.PATENT_IDENTIFIER,
        text=content,
        provenance=user_provenance(snapshot, "background"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change(content, (assertion,))},
    )

    assert "AF-009" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


@pytest.mark.parametrize(
    ("source_text", "changed_text"),
    [
        ("c1ccccc1", "C1CCCCC1"),
        ("CO material", "Co material"),
        ("Ir(ppy)3", "IR(PPY)3"),
    ],
)
def test_exact_source_binding_preserves_chemistry_case(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    source_text: str,
    changed_text: str,
) -> None:
    snapshot = snapshot_factory(background=source_text)
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=927),
        kind=AssertionKind.EXPERIMENTAL_FACT,
        text=changed_text,
        provenance=user_provenance(snapshot, "background"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change(changed_text, (assertion,))},
    )

    assert "AF-009" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_measurement_condition_case_cannot_change_si_prefix(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12.3"),
                unit="%",
                measurement_conditions="1 mA",
            ),
        )
    )
    content = "[condition: 1 MA] efficiency 12.3 %"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=928),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


@pytest.mark.parametrize(
    ("metric", "unit", "first", "second", "content"),
    [
        (
            PerformanceMetric.NMR,
            "ppm",
            Decimal("7.21"),
            Decimal("8.12"),
            "NMR δ 7.21 ppm, NMR δ 8.12 ppm",
        ),
        (
            PerformanceMetric.MASS_SPECTROMETRY,
            "m/z",
            Decimal("500.1"),
            Decimal("600.2"),
            "MS m/z 500.1, MS m/z 600.2",
        ),
    ],
)
def test_multi_scalar_analysis_requires_one_explicit_shared_sample(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    metric: PerformanceMetric,
    unit: str,
    first: Decimal,
    second: Decimal,
    content: str,
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(metric=metric, value=first, unit=unit),
            UserPerformanceDatum(metric=metric, value=second, unit=unit),
        )
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=929),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change(content, (assertion,))},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_multi_scalar_analysis_accepts_repeated_explicit_shared_sample(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.NMR,
                value=Decimal("7.21"),
                unit="ppm",
                sample_label="S1",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.NMR,
                value=Decimal("8.12"),
                unit="ppm",
                sample_label="S1",
            ),
        )
    )
    content = "[시료: S1] NMR δ 7.21 ppm, [시료: S1] NMR δ 8.12 ppm"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=930),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change(content, (assertion,))},
    )

    rule_ids = {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}
    assert "AF-002" not in rule_ids
    assert "AF-009" not in rule_ids


def test_single_nmr_scalar_is_not_misclassified_as_a_multi_value_group(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.NMR,
                value=Decimal("7.21"),
                unit="ppm",
            ),
        )
    )
    content = "NMR delta 7.21 ppm"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=933),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change(content, (assertion,))},
    )

    rule_ids = {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}
    assert "AF-002" not in rule_ids
    assert "AF-009" not in rule_ids


@pytest.mark.parametrize("with_shared_sample", [False, True])
def test_cross_metric_analysis_requires_one_explicit_shared_sample(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    with_shared_sample: bool,
) -> None:
    sample_label = "S1" if with_shared_sample else None
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.NMR,
                value=Decimal("7.21"),
                unit="ppm",
                sample_label=sample_label,
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.MASS_SPECTROMETRY,
                value=Decimal("500.1"),
                unit="m/z",
                sample_label=sample_label,
            ),
        )
    )
    prefix = "[시료: S1] " if with_shared_sample else ""
    content = f"{prefix}NMR delta 7.21 ppm and {prefix}MS m/z 500.1"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=934),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change(content, (assertion,))},
    )

    rule_ids = {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}
    if with_shared_sample:
        assert "AF-002" not in rule_ids
        assert "AF-009" not in rule_ids
    else:
        assert "AF-002" in rule_ids


@pytest.mark.parametrize(
    "content",
    [
        "efficiency 12 %, 1234, efficiency 34 %",
        "efficiency 12 %, 3412, efficiency 34 %",
        "efficiency 12 %, 12, efficiency 34 %",
        "efficiency1234",
    ],
)
def test_quantitative_coverage_cannot_mosaic_supported_fragments(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    content: str,
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12"),
                unit="%",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("34"),
                unit="%",
            ),
        )
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=932),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert "AF-009" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


@pytest.mark.parametrize("separator", [" and ", ", ", " "])
def test_multi_metric_quantities_bind_to_their_nearest_metric_tokens(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    separator: str,
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12"),
                unit="%",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.YIELD,
                value=Decimal("90"),
                unit="%",
            ),
        )
    )
    content = f"efficiency 12 %{separator}yield 90 %"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=936),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    rule_ids = {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}
    assert "AF-002" not in rule_ids
    assert "AF-009" not in rule_ids


def test_device_efficiency_phrase_is_not_misread_as_an_unlabeled_sample(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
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
    content = "소자 효율 12 %"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=950),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert validate_anti_fabrication(snapshot, bundle) == ()


@pytest.mark.parametrize(
    ("metric", "value", "unit", "content"),
    [
        (PerformanceMetric.EFFICIENCY, Decimal("12"), "%", "효율은 12 %"),
        (PerformanceMetric.DRIVING_VOLTAGE, Decimal("3.2"), "V", "전압은 3.2 V"),
        (PerformanceMetric.LIFETIME, Decimal("100"), "h", "수명은 100 h"),
        (PerformanceMetric.YIELD, Decimal("90"), "%", "수율이 90 %"),
    ],
)
def test_korean_metric_particles_are_covered_as_deterministic_grammar(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    metric: PerformanceMetric,
    value: Decimal,
    unit: str,
    content: str,
) -> None:
    snapshot = snapshot_factory(
        performance_data=(UserPerformanceDatum(metric=metric, value=value, unit=unit),)
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=951),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert validate_anti_fabrication(snapshot, bundle) == ()


@pytest.mark.parametrize(
    ("unit", "content"),
    [
        ("cd/A", "전류 효율은 12 cd/A"),
        ("lm/W", "전력 효율은 12 lm/W"),
        ("%", "외부 양자 효율은 12 %"),
    ],
)
def test_standard_oled_efficiency_names_are_covered(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    unit: str,
    content: str,
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12"),
                unit=unit,
            ),
        )
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=952),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert validate_anti_fabrication(snapshot, bundle) == ()


@pytest.mark.parametrize(
    ("metric", "value", "unit", "content"),
    [
        (PerformanceMetric.YIELD, Decimal("90"), "%", "반응 수율은 90 %"),
        (PerformanceMetric.NMR, Decimal("7.21"), "ppm", "1H NMR δ 7.21 ppm"),
        (
            PerformanceMetric.MASS_SPECTROMETRY,
            Decimal("500.1"),
            "m/z",
            "HRMS m/z 500.1",
        ),
    ],
)
def test_standard_synthesis_and_analysis_metric_names_are_covered(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    metric: PerformanceMetric,
    value: Decimal,
    unit: str,
    content: str,
) -> None:
    snapshot = snapshot_factory(
        performance_data=(UserPerformanceDatum(metric=metric, value=value, unit=unit),)
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=953),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EXAMPLES: model_text_change(content, (assertion,))},
    )

    assert validate_anti_fabrication(snapshot, bundle) == ()


@pytest.mark.parametrize(
    ("metric", "value", "unit", "content"),
    [
        (PerformanceMetric.EFFICIENCY, Decimal("12"), "%", "효율은 12 %이다"),
        (
            PerformanceMetric.DRIVING_VOLTAGE,
            Decimal("3.2"),
            "V",
            "구동 전압은 3.2 V이다",
        ),
        (PerformanceMetric.LIFETIME, Decimal("100"), "h", "소자 수명은 100 h이다"),
        (PerformanceMetric.YIELD, Decimal("90"), "%", "합성 수율은 90 %였다"),
        (
            PerformanceMetric.EFFICIENCY,
            Decimal("12"),
            "%",
            "외부 양자 효율(EQE)은 12 %",
        ),
        (PerformanceMetric.EFFICIENCY, Decimal("12"), "%", "소자의 효율은 12 %"),
    ],
)
def test_standard_korean_quantitative_sentence_grammar_is_covered(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    metric: PerformanceMetric,
    value: Decimal,
    unit: str,
    content: str,
) -> None:
    snapshot = snapshot_factory(
        performance_data=(UserPerformanceDatum(metric=metric, value=value, unit=unit),)
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=954),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert validate_anti_fabrication(snapshot, bundle) == ()


@pytest.mark.parametrize(
    "content",
    [
        "색좌표는 x=0.31, y=0.32이다",
        "CIE(x, y) = (0.31, 0.32)",
    ],
)
def test_standard_cie_sentence_notation_is_covered(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    content: str,
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.31"),
                unit="coordinate",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.32"),
                unit="coordinate",
            ),
        )
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=955),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert validate_anti_fabrication(snapshot, bundle) == ()


def test_supported_multi_metric_sentence_allows_bounded_korean_connector(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12"),
                unit="%",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.DRIVING_VOLTAGE,
                value=Decimal("3.2"),
                unit="V",
            ),
        )
    )
    content = "효율은 12 %이고 구동 전압은 3.2 V이다"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=956),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert validate_anti_fabrication(snapshot, bundle) == ()


@pytest.mark.parametrize(
    ("metric", "value", "unit", "content"),
    [
        (
            PerformanceMetric.DRIVING_VOLTAGE,
            Decimal("3.2"),
            "V",
            "소자의 구동 전압은 3.2 V이다",
        ),
        (
            PerformanceMetric.LIFETIME,
            Decimal("100"),
            "h",
            "소자의 수명은 100 h이다",
        ),
    ],
)
def test_device_possessive_prefix_is_covered_for_oled_metrics(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
    metric: PerformanceMetric,
    value: Decimal,
    unit: str,
    content: str,
) -> None:
    snapshot = snapshot_factory(
        performance_data=(UserPerformanceDatum(metric=metric, value=value, unit=unit),)
    )
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=957),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert validate_anti_fabrication(snapshot, bundle) == ()


def test_device_possessive_prefix_is_covered_for_color_coordinates(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.31"),
                unit="coordinate",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.32"),
                unit="coordinate",
            ),
        )
    )
    content = "소자의 색좌표는 x=0.31, y=0.32이다"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=958),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert validate_anti_fabrication(snapshot, bundle) == ()


def test_role_condition_commas_do_not_split_quantitative_context(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12.3"),
                unit="%",
                sample_label="S1",
                measurement_conditions="25 C, 1 mA",
            ),
        )
    )
    content = "[sample: S1] efficiency 12.3 % [condition: 25 C, 1 mA]"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=937),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    rule_ids = {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}
    assert "AF-002" not in rule_ids
    assert "AF-009" not in rule_ids


def test_unseparated_role_groups_cannot_cross_support_quantities(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12"),
                unit="%",
                sample_label="S2",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("34"),
                unit="%",
                sample_label="S1",
            ),
        )
    )
    content = "[sample: S1] efficiency 12 % [sample: S2] efficiency 34 %"
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=940),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert "AF-002" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_quantitative_support_operation_budget_fails_closed(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    performance_data = tuple(
        UserPerformanceDatum(
            metric=PerformanceMetric.EFFICIENCY,
            value=Decimal(index),
            unit="%",
        )
        for index in range(100)
    )
    snapshot = snapshot_factory(performance_data=performance_data)
    content = ", ".join(f"efficiency {index} %" for index in range(100) for _repeat in range(2))
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=938),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    assert "VAL-AF-001" in {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}


def test_duplicate_performance_semantics_stay_within_validation_budget(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=tuple(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("1"),
                unit="%",
            )
            for _index in range(100)
        )
    )
    content = ", ".join("efficiency 1 %" for _index in range(200))
    assertion = TechnicalAssertion(
        assertion_id=UUID(int=939),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=user_provenance(snapshot, "performance_data"),
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.EFFECTS: model_text_change(content, (assertion,))},
    )

    rule_ids = {item.rule_id for item in validate_anti_fabrication(snapshot, bundle)}

    assert "VAL-AF-001" not in rule_ids
    assert "AF-002" not in rule_ids


def test_bundle_wide_reference_scan_budget_fails_closed_before_expensive_validation(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        performance_data=tuple(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("1"),
                unit="%",
            )
            for _index in range(100)
        )
    )
    content = ", ".join("efficiency 1 %" for _index in range(200))
    changes: dict[DraftSection, dict[str, object]] = {}
    for assertion_index, section in enumerate(DraftSection, start=1):
        assertion = TechnicalAssertion(
            assertion_id=UUID(int=940 + assertion_index),
            kind=AssertionKind.QUANTITATIVE_RESULT,
            text=content,
            provenance=user_provenance(snapshot, "performance_data"),
        )
        changes[section] = model_text_change(content, (assertion,))
    bundle = bundle_factory(snapshot, changes=changes)

    started_at = perf_counter()
    findings = validate_anti_fabrication(snapshot, bundle)
    elapsed = perf_counter() - started_at

    assert {item.rule_id for item in findings} == {"VAL-AF-001"}
    assert elapsed < 2.0


def test_bundle_scan_budget_counts_non_performance_references(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    snapshot = snapshot_factory(
        inventive_features=tuple(f"합성 특징 {index}" for index in range(99)),
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("1"),
                unit="%",
            ),
        ),
    )
    performance_reference = user_provenance(snapshot, "performance_data").source_references[0]
    feature_references = user_provenance(snapshot, "inventive_features").source_references
    wide_provenance = Provenance(
        status=ProvenanceStatus.USER_CONFIRMED,
        source_references=(performance_reference, *feature_references),
    )
    content = ", ".join("efficiency 1 %" for _index in range(101))
    effects_assertion = TechnicalAssertion(
        assertion_id=UUID(int=980),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=wide_provenance,
    )
    examples_assertion = TechnicalAssertion(
        assertion_id=UUID(int=981),
        kind=AssertionKind.QUANTITATIVE_RESULT,
        text=content,
        provenance=wide_provenance,
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={
            DraftSection.EFFECTS: model_text_change(content, (effects_assertion,)),
            DraftSection.EXAMPLES: model_text_change(content, (examples_assertion,)),
        },
    )

    started_at = perf_counter()
    findings = validate_anti_fabrication(snapshot, bundle)
    elapsed = perf_counter() - started_at

    assert {item.rule_id for item in findings} == {"VAL-AF-001"}
    assert elapsed < 2.0


def test_repeated_clause_coverage_reuses_block_local_assertion_index(
    snapshot_factory: Callable[..., InputSnapshot],
    bundle_factory: Callable[..., DraftBundle],
) -> None:
    long_clause = "x" * 5_000
    content = long_clause + "\n" + "a\n" * 4_980
    snapshot = snapshot_factory(background=content)
    provenance = user_provenance(snapshot, "background")
    assertions = tuple(
        TechnicalAssertion(
            assertion_id=UUID(int=960 + index),
            kind=AssertionKind.MECHANISM,
            text=long_clause if index < 49 else "a",
            provenance=provenance,
        )
        for index in range(50)
    )
    bundle = grounded_bundle(
        bundle_factory,
        snapshot,
        changes={DraftSection.BACKGROUND: model_text_change(content, assertions)},
    )

    started_at = perf_counter()
    findings = validate_anti_fabrication(snapshot, bundle)
    elapsed = perf_counter() - started_at

    assert findings == ()
    assert elapsed < 2.0
