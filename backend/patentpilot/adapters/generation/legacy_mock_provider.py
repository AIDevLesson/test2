"""Replay-only deterministic mock draft for the historical v1 template."""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import Decimal
from typing import cast
from uuid import NAMESPACE_URL, UUID, uuid5

from patentpilot.domain import (
    MISSING_INPUT_MARKER,
    AssertionKind,
    DraftBlock,
    DraftBundle,
    DraftSection,
    InputFieldReference,
    InputSnapshot,
    PerformanceMetric,
    Provenance,
    ProvenanceStatus,
    TechnicalAssertion,
    validate_anti_fabrication,
)
from patentpilot.domain.drafts import SECTION_SEQUENCE

# This value is part of the historical UUIDv5 namespace. Never change it.
from patentpilot.domain.generation_versions import (
    DRAFT_TEMPLATE_VERSION_V1,
    LEGACY_GENERATION_VERSION_MANIFEST,
)
from patentpilot.domain.inputs import InputValue, PerformanceDatum
from patentpilot.ports.generation import DraftInputNotReadyError, UnsafeDraftError

LEGACY_DRAFT_TEMPLATE_VERSION = DRAFT_TEMPLATE_VERSION_V1
TEMPLATE_VERSION = LEGACY_DRAFT_TEMPLATE_VERSION
_PATENT_IDENTIFIER = re.compile(
    r"(?<![A-Z0-9])(?:"
    r"KR\s*(?:10|20|30)[- ]?(?:\d{4}[- ]?\d{6,7}|\d{6,7})(?:\s*[A-Z]\d?)?|"
    r"WO\s*\d{4}[/\-]\d{4,6}(?:\s*[A-Z]\d?)?|"
    r"PCT[/\-][A-Z]{2}\d{4}[/\-]\d{4,7}|"
    r"US\s*(?:\d{4}[/\-]\d{6,8}|\d{7,11}|\d{1,3}(?:,\d{3}){2,})(?:\s*[A-Z]\d?)?|"
    r"EP\s*\d{7,9}(?:\s*[A-Z]\d?)?|"
    r"JP\s*(?:\d{4}[- ]\d{5,7}|\d{7,10})(?:\s*[A-Z]\d?)?|"
    r"CN\s*\d{8,13}(?:\s*[A-Z]\d?)?)(?![A-Z0-9])|"
    r"(?:공개\s*특허(?:\s*공보)?|등록\s*특허(?:\s*공보)?|특허\s*공보|"
    r"특허|출원|공개|등록)\s*(?:번호)?\s*제?\s*"
    r"(?:10|20|30)[- ]?(?:\d{4}[- ]?\d{6,7}|\d{6,7})\s*호?",
    re.IGNORECASE,
)
REQUIRED_FIELDS = (
    "invention_type",
    "technical_field",
    "invention_idea",
    "problem",
    "solution",
    "inventive_features",
)


def _stable_id(snapshot: InputSnapshot, run_id: UUID, role: str) -> UUID:
    return uuid5(
        NAMESPACE_URL,
        f"patentpilot:{TEMPLATE_VERSION}:{snapshot.case_id}:{snapshot.snapshot_id}:{run_id}:{role}",
    )


def _input_provenance(snapshot: InputSnapshot, *field_names: str) -> Provenance:
    references: list[InputFieldReference] = []
    for field_name in field_names:
        input_value = cast(InputValue[object], getattr(snapshot.inputs, field_name))
        if input_value.value is not None:
            references.extend(
                cast(tuple[InputFieldReference, ...], input_value.provenance.source_references)
            )
    if not references:
        return Provenance(status=ProvenanceStatus.MISSING_INPUT)
    return Provenance(status=ProvenanceStatus.USER_CONFIRMED, source_references=tuple(references))


def _missing_block(snapshot: InputSnapshot, run_id: UUID, section: DraftSection) -> DraftBlock:
    return DraftBlock(
        block_id=_stable_id(snapshot, run_id, f"block:{section.value}"),
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        run_id=run_id,
        section=section,
        sequence=SECTION_SEQUENCE[section],
        content=MISSING_INPUT_MARKER,
        provenance=Provenance(status=ProvenanceStatus.MISSING_INPUT),
    )


def _user_block(
    snapshot: InputSnapshot,
    run_id: UUID,
    section: DraftSection,
    content: str,
    field_names: tuple[str, ...],
    assertions: tuple[TechnicalAssertion, ...] = (),
) -> DraftBlock:
    return DraftBlock(
        block_id=_stable_id(snapshot, run_id, f"block:{section.value}"),
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        run_id=run_id,
        section=section,
        sequence=SECTION_SEQUENCE[section],
        content=content,
        provenance=_input_provenance(snapshot, *field_names),
        assertions=assertions,
    )


def _decimal_text(value: Decimal) -> str:
    return format(value, "f")


def _performance_text(datum: PerformanceDatum) -> str:
    labels = {
        PerformanceMetric.EFFICIENCY: "효율",
        PerformanceMetric.COLOR_COORDINATE_X: "CIE x",
        PerformanceMetric.COLOR_COORDINATE_Y: "CIE y",
        PerformanceMetric.DRIVING_VOLTAGE: "구동전압",
        PerformanceMetric.LIFETIME: "수명",
        PerformanceMetric.YIELD: "수율",
        PerformanceMetric.NMR: "NMR",
        PerformanceMetric.MASS_SPECTROMETRY: "질량분석",
        PerformanceMetric.OTHER: "사용자 성능값",
    }
    prefix = f"[시료: {datum.sample_label}] " if datum.sample_label else ""
    condition = (
        f" [측정조건: {datum.measurement_conditions}]" if datum.measurement_conditions else ""
    )
    return f"{prefix}{labels[datum.metric]} {_decimal_text(datum.value)} {datum.unit}{condition}"


def _performance_assertions(
    snapshot: InputSnapshot, run_id: UUID, section: DraftSection
) -> tuple[TechnicalAssertion, ...]:
    data = snapshot.inputs.performance_data.value or ()
    provenance = _input_provenance(snapshot, "performance_data")
    assertions: list[TechnicalAssertion] = []
    used: set[int] = set()
    for index, datum in enumerate(data):
        if index in used:
            continue
        text = _performance_text(datum)
        if datum.metric is PerformanceMetric.COLOR_COORDINATE_X:
            match = next(
                (
                    (candidate_index, candidate)
                    for candidate_index, candidate in enumerate(data)
                    if candidate_index not in used
                    and candidate.metric is PerformanceMetric.COLOR_COORDINATE_Y
                    and candidate.sample_label == datum.sample_label
                    and candidate.measurement_conditions == datum.measurement_conditions
                ),
                None,
            )
            if match is not None:
                match_index, y_datum = match
                used.add(match_index)
                prefix = f"[시료: {datum.sample_label}] " if datum.sample_label else ""
                condition = (
                    f" [측정조건: {datum.measurement_conditions}]"
                    if datum.measurement_conditions
                    else ""
                )
                text = (
                    f"{prefix}CIE ({_decimal_text(datum.value)}, "
                    f"{_decimal_text(y_datum.value)}){condition}"
                )
        assertions.append(
            TechnicalAssertion(
                assertion_id=_stable_id(snapshot, run_id, f"{section.value}:performance:{index}"),
                kind=AssertionKind.QUANTITATIVE_RESULT,
                text=text,
                provenance=provenance,
            )
        )
        used.add(index)
    return tuple(assertions)


def _input_assertion(
    snapshot: InputSnapshot,
    run_id: UUID,
    section: DraftSection,
    field_name: str,
    text: str,
    kind: AssertionKind,
) -> TechnicalAssertion:
    return TechnicalAssertion(
        assertion_id=_stable_id(snapshot, run_id, f"{section.value}:{field_name}"),
        kind=kind,
        text=text,
        provenance=_input_provenance(snapshot, field_name),
    )


def _identifier_assertions(
    snapshot: InputSnapshot,
    run_id: UUID,
    section: DraftSection,
    field_name: str,
    text: str,
) -> tuple[TechnicalAssertion, ...]:
    return tuple(
        TechnicalAssertion(
            assertion_id=_stable_id(
                snapshot, run_id, f"{section.value}:{field_name}:identifier:{index}"
            ),
            kind=AssertionKind.PATENT_IDENTIFIER,
            text=match.group(0),
            provenance=_input_provenance(snapshot, field_name),
        )
        for index, match in enumerate(_PATENT_IDENTIFIER.finditer(text))
    )


def _joined(values: Iterable[str]) -> str:
    return "\n".join(value for value in values if value)


class LegacyGroundedMockDraftProvider:
    version_manifest = LEGACY_GENERATION_VERSION_MANIFEST

    """Reconstruct the exact historical v1 draft candidate for replay."""

    def generate(self, snapshot: InputSnapshot, *, run_id: UUID) -> DraftBundle:
        snapshot = InputSnapshot.model_validate(snapshot)
        if any(getattr(snapshot.inputs, name).value is None for name in REQUIRED_FIELDS):
            raise DraftInputNotReadyError()
        invention_type = snapshot.inputs.invention_type.value
        features = snapshot.inputs.inventive_features.value
        if invention_type is None or not features:
            raise DraftInputNotReadyError()

        blocks: dict[DraftSection, DraftBlock] = {}
        simple_fields = {
            DraftSection.TECHNICAL_FIELD: "technical_field",
            DraftSection.PROBLEM: "problem",
        }
        title_field = (
            "invention_title"
            if snapshot.inputs.invention_title.value is not None
            else "invention_idea"
        )
        title_value = getattr(snapshot.inputs, title_field).value
        blocks[DraftSection.INVENTION_TITLE] = _user_block(
            snapshot,
            run_id,
            DraftSection.INVENTION_TITLE,
            cast(str, title_value),
            (title_field,),
            _identifier_assertions(
                snapshot,
                run_id,
                DraftSection.INVENTION_TITLE,
                title_field,
                cast(str, title_value),
            ),
        )
        for section, field_name in simple_fields.items():
            value = getattr(snapshot.inputs, field_name).value
            blocks[section] = (
                _user_block(
                    snapshot,
                    run_id,
                    section,
                    value,
                    (field_name,),
                    _identifier_assertions(snapshot, run_id, section, field_name, value),
                )
                if value is not None
                else _missing_block(snapshot, run_id, section)
            )
        background = snapshot.inputs.background.value
        blocks[DraftSection.BACKGROUND] = (
            _user_block(
                snapshot,
                run_id,
                DraftSection.BACKGROUND,
                background,
                ("background",),
                _identifier_assertions(
                    snapshot,
                    run_id,
                    DraftSection.BACKGROUND,
                    "background",
                    background,
                ),
            )
            if background is not None
            else _missing_block(snapshot, run_id, DraftSection.BACKGROUND)
        )

        blocks[DraftSection.SOLUTION] = _user_block(
            snapshot,
            run_id,
            DraftSection.SOLUTION,
            cast(str, snapshot.inputs.solution.value),
            ("solution",),
            _identifier_assertions(
                snapshot,
                run_id,
                DraftSection.SOLUTION,
                "solution",
                cast(str, snapshot.inputs.solution.value),
            ),
        )

        effects_assertions = _performance_assertions(snapshot, run_id, DraftSection.EFFECTS)
        performance_content = _joined(assertion.text for assertion in effects_assertions)
        expected = snapshot.inputs.expected_effects.value
        if expected is not None:
            effects_assertions = (
                _input_assertion(
                    snapshot,
                    run_id,
                    DraftSection.EFFECTS,
                    "expected_effects",
                    expected,
                    AssertionKind.QUALITATIVE_PERFORMANCE,
                ),
                *_identifier_assertions(
                    snapshot,
                    run_id,
                    DraftSection.EFFECTS,
                    "expected_effects",
                    expected,
                ),
                *effects_assertions,
            )
        effects_content = _joined((expected if expected is not None else "", performance_content))
        blocks[DraftSection.EFFECTS] = (
            _user_block(
                snapshot,
                run_id,
                DraftSection.EFFECTS,
                effects_content,
                ("expected_effects", "performance_data"),
                effects_assertions,
            )
            if effects_content
            else _missing_block(snapshot, run_id, DraftSection.EFFECTS)
        )

        synthesis = snapshot.inputs.synthesis_route.value
        example_assertions = _performance_assertions(snapshot, run_id, DraftSection.EXAMPLES)
        example_performance_content = _joined(assertion.text for assertion in example_assertions)
        examples_content = _joined(
            (synthesis if synthesis is not None else "", example_performance_content)
        )
        if synthesis is not None:
            example_assertions = (
                _input_assertion(
                    snapshot,
                    run_id,
                    DraftSection.EXAMPLES,
                    "synthesis_route",
                    synthesis,
                    AssertionKind.EXPERIMENTAL_FACT,
                ),
                *_identifier_assertions(
                    snapshot,
                    run_id,
                    DraftSection.EXAMPLES,
                    "synthesis_route",
                    synthesis,
                ),
                *example_assertions,
            )
        blocks[DraftSection.EXAMPLES] = (
            _user_block(
                snapshot,
                run_id,
                DraftSection.EXAMPLES,
                examples_content,
                ("synthesis_route", "performance_data"),
                example_assertions,
            )
            if examples_content
            else _missing_block(snapshot, run_id, DraftSection.EXAMPLES)
        )
        blocks[DraftSection.CLAIMS] = _missing_block(snapshot, run_id, DraftSection.CLAIMS)

        generation_references = tuple(
            reference
            for name in REQUIRED_FIELDS
            for reference in getattr(snapshot.inputs, name).provenance.source_references
            if isinstance(reference, InputFieldReference)
        )
        bundle = DraftBundle(
            case_id=snapshot.case_id,
            snapshot_id=snapshot.snapshot_id,
            run_id=run_id,
            invention_type=invention_type,
            generation_input_references=generation_references,
            blocks=tuple(blocks[section] for section in DraftSection),
        )
        findings = validate_anti_fabrication(snapshot, bundle)
        if findings:
            raise UnsafeDraftError(tuple(sorted({finding.code for finding in findings})))
        return bundle
