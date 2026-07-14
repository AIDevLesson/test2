from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from patentpilot.adapters.generation import GroundedMockDraftProvider
from patentpilot.domain import (
    MISSING_INPUT_MARKER,
    AssertionKind,
    DraftSection,
    InputFieldReference,
    InputSnapshot,
    InventionType,
    PerformanceMetric,
    ProvenanceStatus,
    StructureInput,
    TemplateFragmentId,
    UserInventionInput,
    UserPerformanceDatum,
    validate_anti_fabrication,
)
from patentpilot.ports.generation import DraftInputNotReadyError, UnsafeDraftError

CASE_ID = UUID("00000000-0000-0000-0000-000000000601")
SNAPSHOT_ID = UUID("00000000-0000-0000-0000-000000000602")
RUN_ID = UUID("00000000-0000-0000-0000-000000000603")


def snapshot(**changes: object) -> InputSnapshot:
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


def test_same_snapshot_template_and_run_are_deterministic() -> None:
    provider = GroundedMockDraftProvider()
    first = provider.generate(snapshot(), run_id=RUN_ID)
    second = provider.generate(snapshot(), run_id=RUN_ID)
    assert first == second
    assert first.model_dump_json() == second.model_dump_json()


def test_returns_seven_sections_and_claim_placeholder_in_canonical_order() -> None:
    bundle = GroundedMockDraftProvider().generate(snapshot(), run_id=RUN_ID)
    assert tuple(block.section for block in bundle.blocks) == tuple(DraftSection)
    assert len(bundle.blocks[:-1]) == 7
    assert bundle.blocks[-1].section is DraftSection.CLAIMS
    assert bundle.blocks[-1].content == MISSING_INPUT_MARKER
    assert bundle.claims == ()
    assert bundle.prior_art_status.value == "not_searched"
    assert bundle.draft_warning == "법률 검토 전 초안"


def test_optional_absence_stays_explicitly_missing() -> None:
    bundle = GroundedMockDraftProvider().generate(snapshot(invention_title=None), run_id=RUN_ID)
    missing = {block.section for block in bundle.blocks if block.content == MISSING_INPUT_MARKER}
    assert missing == {
        DraftSection.BACKGROUND,
        DraftSection.EFFECTS,
        DraftSection.EXAMPLES,
        DraftSection.CLAIMS,
    }
    assert all(
        block.provenance.status is ProvenanceStatus.MISSING_INPUT
        for block in bundle.blocks
        if block.section in missing
    )


def test_synthesis_and_user_performance_are_reflected_with_exact_sources() -> None:
    datum = UserPerformanceDatum(
        metric=PerformanceMetric.EFFICIENCY,
        value=Decimal("12.3"),
        unit="%",
        sample_label="합성 시료 A",
        measurement_conditions="합성 측정 조건",
    )
    source = snapshot(
        synthesis_route="사용자가 화합물 A를 합성하였다",
        expected_effects="사용자가 입력한 기대 효과",
        performance_data=(datum,),
    )
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    effects = bundle.blocks[5]
    examples = bundle.blocks[6]
    expected_text = "[시료: 합성 시료 A] 효율 12.3 % [측정조건: 합성 측정 조건]"
    assert expected_text in effects.content
    assert expected_text in examples.content
    assert "사용자가 화합물 A를 합성하였다" in examples.content
    assert validate_anti_fabrication(source, bundle) == ()
    assert all(
        isinstance(reference, InputFieldReference)
        for assertion in effects.assertions
        for reference in assertion.provenance.source_references
    )


def test_core_sections_use_versioned_labels_and_exact_field_provenance() -> None:
    source = snapshot(
        background="사용자 제공 배경",
        structure=StructureInput(smiles="CCO"),
    )
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)

    assert bundle.blocks[1].content == "사용자 제공 기술분야\n합성 테스트 OLED 기술분야"
    assert bundle.blocks[2].content == "사용자 제공 배경기술\n사용자 제공 배경"
    assert bundle.blocks[3].content == "사용자 제공 기술적 과제\n합성 테스트 해결과제"
    assert bundle.blocks[4].content == "\n".join(
        (
            "사용자 제공 발명 아이디어",
            "합성 테스트 발명 아이디어",
            "사용자 제공 해결수단",
            "합성 테스트 해결수단",
            "사용자 제공 핵심 발명 특징",
            "합성 테스트 특징 A",
            "합성 테스트 특징 B",
            "사용자 제공 대표 구조 SMILES",
            "CCO",
        )
    )

    expected_paths = {
        "합성 테스트 OLED 기술분야": "/technical_field",
        "사용자 제공 배경": "/background",
        "합성 테스트 해결과제": "/problem",
        "합성 테스트 발명 아이디어": "/invention_idea",
        "합성 테스트 해결수단": "/solution",
        "합성 테스트 특징 A": "/inventive_features/0",
        "합성 테스트 특징 B": "/inventive_features/1",
        "CCO": "/representative_smiles",
    }
    assertions = tuple(assertion for block in bundle.blocks for assertion in block.assertions)
    for text, field_path in expected_paths.items():
        matching = tuple(
            assertion
            for assertion in assertions
            if assertion.text == text and assertion.kind is not AssertionKind.FORMATTING
        )
        assert len(matching) == 1
        assert len(matching[0].provenance.source_references) == 1
        reference = matching[0].provenance.source_references[0]
        assert isinstance(reference, InputFieldReference)
        assert reference.field_path == field_path

    formatting = tuple(
        assertion for assertion in assertions if assertion.kind is AssertionKind.FORMATTING
    )
    assert formatting
    assert all(
        assertion.provenance.status is ProvenanceStatus.MODEL_SUGGESTED
        and assertion.template_fragment_id is not None
        for assertion in formatting
    )
    assert validate_anti_fabrication(source, bundle) == ()


def test_unicode_source_clauses_remain_byte_for_byte_user_text() -> None:
    technical_field = "C₆H₆ 기반 OLED – 발광 기술"  # noqa: RUF001
    solution = "C₆H₆ 유도체를 포함한다 – 단, 수치는 제시하지 않는다"  # noqa: RUF001
    source = snapshot(technical_field=technical_field, solution=solution)
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)

    assert technical_field in bundle.blocks[1].content
    assert solution in bundle.blocks[4].content
    assert any(assertion.text == technical_field for assertion in bundle.blocks[1].assertions)
    assert any(assertion.text == solution for assertion in bundle.blocks[4].assertions)
    assert validate_anti_fabrication(source, bundle) == ()


def test_expected_effects_and_measured_results_have_distinct_labels_and_provenance() -> None:
    datum = UserPerformanceDatum(
        metric=PerformanceMetric.EFFICIENCY,
        value=Decimal("12.3"),
        unit="%",
        sample_label="합성 시료 A",
        measurement_conditions="합성 측정 조건",
    )
    source = snapshot(
        expected_effects="사용자가 입력한 기대 효과",
        performance_data=(datum,),
    )
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    result = "[시료: 합성 시료 A] 효율 12.3 % [측정조건: 합성 측정 조건]"
    effects = bundle.blocks[5]
    assert effects.content == "\n".join(
        (
            "사용자 기대 효과(실제 측정 결과 아님)",
            "사용자가 입력한 기대 효과",
            "사용자 제공 실제 측정값",
            result,
        )
    )

    expected_assertion = next(
        assertion
        for assertion in effects.assertions
        if assertion.text == "사용자가 입력한 기대 효과"
    )
    measured_assertion = next(
        assertion for assertion in effects.assertions if assertion.text == result
    )
    expected_reference = expected_assertion.provenance.source_references[0]
    measured_reference = measured_assertion.provenance.source_references[0]
    assert isinstance(expected_reference, InputFieldReference)
    assert isinstance(measured_reference, InputFieldReference)
    assert expected_reference.field_path == "/expected_effects"
    assert measured_reference.field_path == "/performance_data/0"
    assert {
        assertion.template_fragment_id
        for assertion in effects.assertions
        if assertion.kind is AssertionKind.FORMATTING
    } == {
        TemplateFragmentId.EXPECTED_EFFECTS_LABEL,
        TemplateFragmentId.MEASURED_RESULTS_LABEL,
    }


def test_each_performance_assertion_uses_only_its_exact_rows() -> None:
    source = snapshot(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=Decimal("12.3"),
                unit="%",
                sample_label="시료 A",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.DRIVING_VOLTAGE,
                value=Decimal("3.2"),
                unit="V",
                sample_label="시료 A",
            ),
        )
    )
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    quantitative = tuple(
        assertion
        for assertion in bundle.blocks[5].assertions
        if assertion.kind is AssertionKind.QUANTITATIVE_RESULT
    )

    assert len(quantitative) == 2
    assert all(
        isinstance(reference, InputFieldReference)
        for assertion in quantitative
        for reference in assertion.provenance.source_references
    )
    assert [
        tuple(
            reference.field_path
            for reference in assertion.provenance.source_references
            if isinstance(reference, InputFieldReference)
        )
        for assertion in quantitative
    ] == [("/performance_data/0",), ("/performance_data/1",)]


def test_cie_assertion_uses_exactly_the_paired_xy_rows() -> None:
    source = snapshot(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.20"),
                unit="coordinate",
                sample_label="시료 A",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.35"),
                unit="coordinate",
                sample_label="시료 A",
            ),
        )
    )
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    assertion = next(
        item
        for item in bundle.blocks[5].assertions
        if item.kind is AssertionKind.QUANTITATIVE_RESULT
    )

    assert all(
        isinstance(reference, InputFieldReference)
        for reference in assertion.provenance.source_references
    )
    assert tuple(
        reference.field_path
        for reference in assertion.provenance.source_references
        if isinstance(reference, InputFieldReference)
    ) == (
        "/performance_data/0",
        "/performance_data/1",
    )


@pytest.mark.parametrize(
    "expected_effects",
    [
        "효율 향상이 예상된다",
        "분석 결과 처리 속도를 개선할 것으로 기대된다",
    ],
)
def test_uncertain_expected_effect_is_preserved_without_becoming_measured_result(
    expected_effects: str,
) -> None:
    source = snapshot(expected_effects=expected_effects)
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    effects = bundle.blocks[5]

    assert effects.content == "\n".join(("사용자 기대 효과(실제 측정 결과 아님)", expected_effects))
    assertion = next(
        assertion for assertion in effects.assertions if assertion.text == expected_effects
    )
    assert assertion.kind is AssertionKind.QUALITATIVE_PERFORMANCE
    assert TemplateFragmentId.MEASURED_RESULTS_LABEL not in {
        item.template_fragment_id for item in effects.assertions
    }
    assert validate_anti_fabrication(source, bundle) == ()


def test_confirmed_multiclause_synthesis_keeps_clause_level_grounding() -> None:
    source = snapshot(synthesis_route="중간체 A를 합성하였다. 생성물을 분석하였다")
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    examples = bundle.blocks[6]
    source_assertions = tuple(
        assertion
        for assertion in examples.assertions
        if assertion.kind is AssertionKind.EXPERIMENTAL_FACT
    )

    assert {assertion.text for assertion in source_assertions} == {
        "중간체 A를 합성하였다",
        "생성물을 분석하였다",
    }
    assert all(
        isinstance(assertion.provenance.source_references[0], InputFieldReference)
        and assertion.provenance.source_references[0].field_path == "/synthesis_route"
        for assertion in source_assertions
    )
    assert validate_anti_fabrication(source, bundle) == ()


@pytest.mark.parametrize(
    "synthesis_route",
    [
        "향후 합성할 예정이다",
        "추후 제조할 계획이다",
        "화합물 A를 합성한다",
        "화합물 A를 합성할 수 있다",
        "화합물 A를 합성하고자 한다",
        "화합물 A를 합성할 것이다",
        "화합물 A를 합성하려 한다",
        "화합물 A를 합성하겠다",
        "화합물 A를 합성하기로 했다",
        "화합물 A를 합성해 볼 것이다",
        "화합물 A의 합성을 추진한다",
        "화합물 A의 합성을 시도할 예정이다",
        "화합물 A를 합성을 목표로 한다",
        "화합물 A의 합성을 고려한다",
        "합성을 진행할 예정이다",
        "합성을 준비 중이다",
        "The material will be synthesized later",
        "We will synthesize the material",
        "We plan to synthesize the material",
        "We aim to synthesize the material",
        "We intend on synthesizing the material",
        "Synthesis of compound A is under consideration",
        "Compound A is slated for synthesis",
        "We hope to synthesize compound A",
        "We propose the synthesis of compound A",
        "We contemplate synthesizing compound A",
        "Compound A is scheduled to be synthesized",
        "Synthesis will occur next week",
        "합성을 염두에 둔다",
        "We aspire toward synthesis",
        "신규 화합물의 합성을 희망하며 기존 시료를 분석하였다",
        "새 물질 제조를 염두에 두고 대조군을 측정하였다",
        "합성을 보류한 채 기존 생성물을 확인하였다",
        "Synthesis remains pending while sample B was measured",
        "We are going to synthesize the material",
        "The material is to be synthesized",
        "The material can be synthesized",
        "The material should be synthesized",
        "The material would be synthesized",
        "A proposed synthesis route",
    ],
)
def test_unconfirmed_or_future_synthesis_is_generation_blocked(synthesis_route: str) -> None:
    with pytest.raises(DraftInputNotReadyError, match="not ready"):
        GroundedMockDraftProvider().generate(
            snapshot(synthesis_route=synthesis_route),
            run_id=RUN_ID,
        )


def test_assertion_budget_overflow_fails_as_a_generation_error() -> None:
    source = snapshot(inventive_features=tuple(f"특징 {index}" for index in range(46)))

    with pytest.raises(DraftInputNotReadyError, match="not ready"):
        GroundedMockDraftProvider().generate(source, run_id=RUN_ID)


@pytest.mark.parametrize(
    "synthesis_route",
    [
        "후속 처리로 생성물을 정제하였다",
        "예상보다 많은 생성물을 실제로 얻었다",
        "합성 계획을 변경한 후 화합물 A를 합성하였다",
        "The product was found to be pure",
        "The planned route was replaced, and compound A was synthesized",
        "부반응 가능성을 평가하였다",
        "향후 분석용 시료를 합성하였다",
        "합성 가능성을 검토한 뒤 실제로 합성하였다",
    ],
)
def test_confirmed_synthesis_context_is_not_blocked_by_incidental_words(
    synthesis_route: str,
) -> None:
    source = snapshot(synthesis_route=synthesis_route)
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)

    assert synthesis_route in bundle.blocks[6].content
    assert validate_anti_fabrication(source, bundle) == ()


@pytest.mark.parametrize(
    "expected_effects",
    [
        "실험 결과 효율이 향상되었다",
        "측정 결과 수명이 길었다",
        "The test results showed improved efficiency",
        "효율 향상을 확인하였다",
        "The experiment confirmed higher efficiency",
        "효율이 증가했다",
        "구동 전압이 감소했다",
        "The efficiency increased",
        "The test yielded higher efficiency",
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
def test_completed_results_cannot_be_entered_as_expected_effects(expected_effects: str) -> None:
    with pytest.raises(DraftInputNotReadyError, match="not ready"):
        GroundedMockDraftProvider().generate(
            snapshot(expected_effects=expected_effects),
            run_id=RUN_ID,
        )


@pytest.mark.parametrize(
    "legal_conclusion",
    [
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
def test_definitive_legal_conclusions_are_not_emitted(legal_conclusion: str) -> None:
    with pytest.raises(UnsafeDraftError, match="failed grounded-output"):
        GroundedMockDraftProvider().generate(
            snapshot(expected_effects=legal_conclusion),
            run_id=RUN_ID,
        )


@pytest.mark.parametrize(
    ("metric", "unit"),
    [
        (PerformanceMetric.EFFICIENCY, "%"),
        (PerformanceMetric.DRIVING_VOLTAGE, "V"),
        (PerformanceMetric.LIFETIME, "h"),
        (PerformanceMetric.YIELD, "%"),
        (PerformanceMetric.NMR, "ppm"),
        (PerformanceMetric.MASS_SPECTROMETRY, "m/z"),
    ],
)
def test_each_approved_performance_metric_remains_grounded(
    metric: PerformanceMetric, unit: str
) -> None:
    datum = UserPerformanceDatum(
        metric=metric,
        value=Decimal("1.2"),
        unit=unit,
        sample_label="합성 시료",
    )
    source = snapshot(performance_data=(datum,))
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    assert validate_anti_fabrication(source, bundle) == ()


def test_max_ready_performance_rows_generate_within_validation_budget() -> None:
    performance_data = tuple(
        UserPerformanceDatum(
            metric=PerformanceMetric.EFFICIENCY,
            value=Decimal(index + 1),
            unit="%",
            sample_label=f"시료 {index}",
        )
        for index in range(49)
    )
    source = snapshot(performance_data=performance_data)

    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)

    assert len(bundle.blocks[5].assertions) == 50
    assert len(bundle.blocks[6].assertions) == 50
    assert validate_anti_fabrication(source, bundle) == ()


def test_max_ready_cie_pairs_generate_within_validation_budget() -> None:
    performance_data = tuple(
        datum
        for index in range(49)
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
    source = snapshot(performance_data=performance_data)

    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)

    assert len(bundle.blocks[5].assertions) == 50
    assert len(bundle.blocks[6].assertions) == 50
    assert validate_anti_fabrication(source, bundle) == ()


def test_color_coordinates_require_and_render_an_exact_pair() -> None:
    source = snapshot(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.20"),
                unit="coordinate",
                sample_label="합성 시료",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.35"),
                unit="coordinate",
                sample_label="합성 시료",
            ),
        )
    )
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    assert "[시료: 합성 시료] CIE (0.20, 0.35)" in bundle.blocks[5].content
    assert validate_anti_fabrication(source, bundle) == ()


def test_color_coordinates_render_xy_semantics_when_input_rows_are_y_then_x() -> None:
    source = snapshot(
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=Decimal("0.35"),
                unit="coordinate",
                sample_label="합성 시료",
            ),
            UserPerformanceDatum(
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=Decimal("0.20"),
                unit="coordinate",
                sample_label="합성 시료",
            ),
        )
    )
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    assertion = next(
        item
        for item in bundle.blocks[5].assertions
        if item.kind is AssertionKind.QUANTITATIVE_RESULT
    )

    assert assertion.text == "[시료: 합성 시료] CIE (0.20, 0.35)"
    assert tuple(
        reference.field_path
        for reference in assertion.provenance.source_references
        if isinstance(reference, InputFieldReference)
    ) == ("/performance_data/1", "/performance_data/0")
    assert validate_anti_fabrication(source, bundle) == ()


@pytest.mark.parametrize(
    "datum",
    [
        UserPerformanceDatum(
            metric=PerformanceMetric.COLOR_COORDINATE_X,
            value=Decimal("0.20"),
            unit="coordinate",
        ),
        UserPerformanceDatum(
            metric=PerformanceMetric.OTHER,
            value=Decimal("1.2"),
            unit="사용자 단위",
        ),
    ],
)
def test_ambiguous_performance_is_not_reworded(datum: UserPerformanceDatum) -> None:
    with pytest.raises(UnsafeDraftError, match="failed grounded-output"):
        GroundedMockDraftProvider().generate(snapshot(performance_data=(datum,)), run_id=RUN_ID)


@pytest.mark.parametrize(
    "identifier",
    ["KR 10-2024-1234567", "WO 2024/123456", "특허 제10-2024-1234567호"],
)
def test_user_provided_background_identifier_is_not_invented_or_upgraded(
    identifier: str,
) -> None:
    source = snapshot(background=f"사용자 제공 배경 {identifier}")
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    background = bundle.blocks[2]
    assert identifier in background.content
    assert background.provenance.status is ProvenanceStatus.USER_CONFIRMED
    assert validate_anti_fabrication(source, bundle) == ()


def test_no_performance_input_produces_no_performance_number() -> None:
    bundle = GroundedMockDraftProvider().generate(snapshot(), run_id=RUN_ID)
    assert all("12.3" not in block.content for block in bundle.blocks)


@pytest.mark.parametrize(
    "missing", ["invention_type", "technical_field", "invention_idea", "problem", "solution"]
)
def test_required_input_absence_is_not_silently_completed(missing: str) -> None:
    with pytest.raises(DraftInputNotReadyError, match="not ready"):
        GroundedMockDraftProvider().generate(snapshot(**{missing: None}), run_id=RUN_ID)


def test_feature_absence_is_not_silently_completed() -> None:
    with pytest.raises(DraftInputNotReadyError, match="not ready"):
        GroundedMockDraftProvider().generate(snapshot(inventive_features=()), run_id=RUN_ID)
