from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from patentpilot.adapters.generation import GroundedMockDraftProvider
from patentpilot.domain import (
    MISSING_INPUT_MARKER,
    DraftSection,
    InputFieldReference,
    InputSnapshot,
    InventionType,
    PerformanceMetric,
    ProvenanceStatus,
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
        synthesis_route="사용자 합성 경로",
        expected_effects="사용자가 입력한 기대 효과",
        performance_data=(datum,),
    )
    bundle = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    effects = bundle.blocks[5]
    examples = bundle.blocks[6]
    expected_text = "[시료: 합성 시료 A] 효율 12.3 % [측정조건: 합성 측정 조건]"
    assert expected_text in effects.content
    assert expected_text in examples.content
    assert "사용자 합성 경로" in examples.content
    assert validate_anti_fabrication(source, bundle) == ()
    assert all(
        isinstance(reference, InputFieldReference)
        for assertion in effects.assertions
        for reference in assertion.provenance.source_references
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
