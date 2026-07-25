"""Deterministic mock draft assembled only from immutable user input."""

from __future__ import annotations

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
    TemplateFragmentId,
    contains_completed_result_language,
    contains_uncertain_source_language,
    grounded_assertion_kinds,
    patent_identifier_occurrences,
    split_grounded_clauses,
    validate_anti_fabrication,
)
from patentpilot.domain.base import MAX_ASSERTIONS_PER_BLOCK
from patentpilot.domain.drafts import SECTION_SEQUENCE, TEMPLATE_FRAGMENT_TEXT
from patentpilot.domain.generation_versions import (
    CURRENT_GENERATION_VERSION_MANIFEST,
    DRAFT_TEMPLATE_VERSION_V2,
)
from patentpilot.domain.inputs import InputValue, PerformanceDatum
from patentpilot.ports.generation import DraftInputNotReadyError, UnsafeDraftError

TEMPLATE_VERSION = DRAFT_TEMPLATE_VERSION_V2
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


def _field_provenance(
    snapshot: InputSnapshot,
    field_name: str,
    *,
    item_index: int | None = None,
) -> Provenance:
    input_value = cast(InputValue[object], getattr(snapshot.inputs, field_name))
    references = tuple(
        reference
        for reference in input_value.provenance.source_references
        if isinstance(reference, InputFieldReference)
    )
    if item_index is not None:
        references = references[item_index : item_index + 1]
    if not references:
        return Provenance(status=ProvenanceStatus.MISSING_INPUT)
    return Provenance(
        status=ProvenanceStatus.USER_CONFIRMED,
        source_references=references,
    )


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
    if len(assertions) > MAX_ASSERTIONS_PER_BLOCK:
        raise DraftInputNotReadyError()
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
    input_references = tuple(
        reference
        for reference in snapshot.inputs.performance_data.provenance.source_references
        if isinstance(reference, InputFieldReference)
    )
    if len(input_references) != len(data):
        raise DraftInputNotReadyError()
    assertions: list[TechnicalAssertion] = []
    used: set[int] = set()
    for index, datum in enumerate(data):
        if index in used:
            continue
        text = _performance_text(datum)
        support_indexes = [index]
        if datum.metric in {
            PerformanceMetric.COLOR_COORDINATE_X,
            PerformanceMetric.COLOR_COORDINATE_Y,
        }:
            counterpart_metric = (
                PerformanceMetric.COLOR_COORDINATE_Y
                if datum.metric is PerformanceMetric.COLOR_COORDINATE_X
                else PerformanceMetric.COLOR_COORDINATE_X
            )
            match = next(
                (
                    (candidate_index, candidate)
                    for candidate_index, candidate in enumerate(data)
                    if candidate_index not in used
                    and candidate_index != index
                    and candidate.metric is counterpart_metric
                    and candidate.sample_label == datum.sample_label
                    and candidate.measurement_conditions == datum.measurement_conditions
                ),
                None,
            )
            if match is not None:
                match_index, counterpart = match
                used.add(match_index)
                x_index, x_datum = (
                    (index, datum)
                    if datum.metric is PerformanceMetric.COLOR_COORDINATE_X
                    else (match_index, counterpart)
                )
                y_index, y_datum = (
                    (index, datum)
                    if datum.metric is PerformanceMetric.COLOR_COORDINATE_Y
                    else (match_index, counterpart)
                )
                support_indexes = [x_index, y_index]
                prefix = f"[시료: {datum.sample_label}] " if datum.sample_label else ""
                condition = (
                    f" [측정조건: {datum.measurement_conditions}]"
                    if datum.measurement_conditions
                    else ""
                )
                text = (
                    f"{prefix}CIE ({_decimal_text(x_datum.value)}, "
                    f"{_decimal_text(y_datum.value)}){condition}"
                )
        provenance = Provenance(
            status=ProvenanceStatus.USER_CONFIRMED,
            source_references=tuple(input_references[item] for item in support_indexes),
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


def _formatting_assertion(
    snapshot: InputSnapshot,
    run_id: UUID,
    section: DraftSection,
    fragment_id: TemplateFragmentId,
) -> TechnicalAssertion:
    return TechnicalAssertion(
        assertion_id=_stable_id(
            snapshot,
            run_id,
            f"{section.value}:format:{fragment_id.value}",
        ),
        kind=AssertionKind.FORMATTING,
        text=TEMPLATE_FRAGMENT_TEXT[fragment_id],
        provenance=Provenance(status=ProvenanceStatus.MODEL_SUGGESTED),
        template_fragment_id=fragment_id,
    )


def _source_assertions(
    snapshot: InputSnapshot,
    run_id: UUID,
    section: DraftSection,
    field_name: str,
    text: str,
    *,
    item_index: int | None = None,
) -> tuple[TechnicalAssertion, ...]:
    provenance = _field_provenance(snapshot, field_name, item_index=item_index)
    role = field_name if item_index is None else f"{field_name}:{item_index}"
    assertions = tuple(
        TechnicalAssertion(
            assertion_id=_stable_id(
                snapshot,
                run_id,
                f"{section.value}:{role}:clause:{clause_index}:{kind_index}:{kind.value}",
            ),
            kind=kind,
            text=clause,
            provenance=provenance,
        )
        for clause_index, clause in enumerate(split_grounded_clauses(text))
        for kind_index, kind in enumerate(grounded_assertion_kinds(clause))
    )
    return (
        *assertions,
        *_identifier_assertions(
            snapshot,
            run_id,
            section,
            field_name,
            text,
            item_index=item_index,
        ),
    )


def _identifier_assertions(
    snapshot: InputSnapshot,
    run_id: UUID,
    section: DraftSection,
    field_name: str,
    text: str,
    *,
    item_index: int | None = None,
) -> tuple[TechnicalAssertion, ...]:
    role = field_name if item_index is None else f"{field_name}:{item_index}"
    return tuple(
        TechnicalAssertion(
            assertion_id=_stable_id(snapshot, run_id, f"{section.value}:{role}:identifier:{index}"),
            kind=AssertionKind.PATENT_IDENTIFIER,
            text=identifier,
            provenance=_field_provenance(snapshot, field_name, item_index=item_index),
        )
        for index, identifier in enumerate(patent_identifier_occurrences(text))
    )


def _joined(values: Iterable[str]) -> str:
    return "\n".join(value for value in values if value)


class GroundedMockDraftProvider:
    version_manifest = CURRENT_GENERATION_VERSION_MANIFEST

    """Create a schema-valid draft without inference, completion, or external calls."""

    def generate(self, snapshot: InputSnapshot, *, run_id: UUID) -> DraftBundle:
        snapshot = InputSnapshot.model_validate(snapshot)
        if any(getattr(snapshot.inputs, name).value is None for name in REQUIRED_FIELDS):
            raise DraftInputNotReadyError()
        invention_type = snapshot.inputs.invention_type.value
        features = snapshot.inputs.inventive_features.value
        if invention_type is None or not features:
            raise DraftInputNotReadyError()

        blocks: dict[DraftSection, DraftBlock] = {}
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
        technical_field = cast(str, snapshot.inputs.technical_field.value)
        blocks[DraftSection.TECHNICAL_FIELD] = _user_block(
            snapshot,
            run_id,
            DraftSection.TECHNICAL_FIELD,
            _joined(
                (
                    TEMPLATE_FRAGMENT_TEXT[TemplateFragmentId.TECHNICAL_FIELD_LABEL],
                    technical_field,
                )
            ),
            ("technical_field",),
            (
                _formatting_assertion(
                    snapshot,
                    run_id,
                    DraftSection.TECHNICAL_FIELD,
                    TemplateFragmentId.TECHNICAL_FIELD_LABEL,
                ),
                *_source_assertions(
                    snapshot,
                    run_id,
                    DraftSection.TECHNICAL_FIELD,
                    "technical_field",
                    technical_field,
                ),
            ),
        )

        problem = cast(str, snapshot.inputs.problem.value)
        blocks[DraftSection.PROBLEM] = _user_block(
            snapshot,
            run_id,
            DraftSection.PROBLEM,
            _joined((TEMPLATE_FRAGMENT_TEXT[TemplateFragmentId.PROBLEM_LABEL], problem)),
            ("problem",),
            (
                _formatting_assertion(
                    snapshot,
                    run_id,
                    DraftSection.PROBLEM,
                    TemplateFragmentId.PROBLEM_LABEL,
                ),
                *_source_assertions(
                    snapshot,
                    run_id,
                    DraftSection.PROBLEM,
                    "problem",
                    problem,
                ),
            ),
        )
        background = snapshot.inputs.background.value
        blocks[DraftSection.BACKGROUND] = (
            _user_block(
                snapshot,
                run_id,
                DraftSection.BACKGROUND,
                _joined(
                    (
                        TEMPLATE_FRAGMENT_TEXT[TemplateFragmentId.BACKGROUND_LABEL],
                        background,
                    )
                ),
                ("background",),
                (
                    _formatting_assertion(
                        snapshot,
                        run_id,
                        DraftSection.BACKGROUND,
                        TemplateFragmentId.BACKGROUND_LABEL,
                    ),
                    *_source_assertions(
                        snapshot,
                        run_id,
                        DraftSection.BACKGROUND,
                        "background",
                        background,
                    ),
                ),
            )
            if background is not None
            else _missing_block(snapshot, run_id, DraftSection.BACKGROUND)
        )

        invention_idea = cast(str, snapshot.inputs.invention_idea.value)
        solution = cast(str, snapshot.inputs.solution.value)
        solution_parts = [
            TEMPLATE_FRAGMENT_TEXT[TemplateFragmentId.INVENTION_IDEA_LABEL],
            invention_idea,
            TEMPLATE_FRAGMENT_TEXT[TemplateFragmentId.SOLUTION_LABEL],
            solution,
            TEMPLATE_FRAGMENT_TEXT[TemplateFragmentId.INVENTIVE_FEATURES_LABEL],
            *features,
        ]
        solution_fields = ["invention_idea", "solution", "inventive_features"]
        solution_assertions: list[TechnicalAssertion] = [
            _formatting_assertion(
                snapshot,
                run_id,
                DraftSection.SOLUTION,
                TemplateFragmentId.INVENTION_IDEA_LABEL,
            ),
            *_source_assertions(
                snapshot,
                run_id,
                DraftSection.SOLUTION,
                "invention_idea",
                invention_idea,
            ),
            _formatting_assertion(
                snapshot,
                run_id,
                DraftSection.SOLUTION,
                TemplateFragmentId.SOLUTION_LABEL,
            ),
            *_source_assertions(
                snapshot,
                run_id,
                DraftSection.SOLUTION,
                "solution",
                solution,
            ),
            _formatting_assertion(
                snapshot,
                run_id,
                DraftSection.SOLUTION,
                TemplateFragmentId.INVENTIVE_FEATURES_LABEL,
            ),
        ]
        for feature_index, feature in enumerate(features):
            solution_assertions.extend(
                _source_assertions(
                    snapshot,
                    run_id,
                    DraftSection.SOLUTION,
                    "inventive_features",
                    feature,
                    item_index=feature_index,
                )
            )
        representative_smiles = snapshot.inputs.representative_smiles.value
        if representative_smiles is not None:
            solution_parts.extend(
                (
                    TEMPLATE_FRAGMENT_TEXT[TemplateFragmentId.REPRESENTATIVE_SMILES_LABEL],
                    representative_smiles,
                )
            )
            solution_fields.append("representative_smiles")
            solution_assertions.extend(
                (
                    _formatting_assertion(
                        snapshot,
                        run_id,
                        DraftSection.SOLUTION,
                        TemplateFragmentId.REPRESENTATIVE_SMILES_LABEL,
                    ),
                    *_source_assertions(
                        snapshot,
                        run_id,
                        DraftSection.SOLUTION,
                        "representative_smiles",
                        representative_smiles,
                    ),
                )
            )
        blocks[DraftSection.SOLUTION] = _user_block(
            snapshot,
            run_id,
            DraftSection.SOLUTION,
            _joined(solution_parts),
            tuple(solution_fields),
            tuple(solution_assertions),
        )

        effects_assertions = _performance_assertions(snapshot, run_id, DraftSection.EFFECTS)
        performance_content = _joined(assertion.text for assertion in effects_assertions)
        expected = snapshot.inputs.expected_effects.value
        if expected is not None and contains_completed_result_language(expected):
            raise DraftInputNotReadyError()
        effects_parts: list[str] = []
        structured_effect_assertions: list[TechnicalAssertion] = []
        if expected is not None:
            effects_parts.extend(
                (
                    TEMPLATE_FRAGMENT_TEXT[TemplateFragmentId.EXPECTED_EFFECTS_LABEL],
                    expected,
                )
            )
            structured_effect_assertions.extend(
                (
                    _formatting_assertion(
                        snapshot,
                        run_id,
                        DraftSection.EFFECTS,
                        TemplateFragmentId.EXPECTED_EFFECTS_LABEL,
                    ),
                    *_source_assertions(
                        snapshot,
                        run_id,
                        DraftSection.EFFECTS,
                        "expected_effects",
                        expected,
                    ),
                )
            )
        if performance_content:
            effects_parts.extend(
                (
                    TEMPLATE_FRAGMENT_TEXT[TemplateFragmentId.MEASURED_RESULTS_LABEL],
                    performance_content,
                )
            )
            structured_effect_assertions.extend(
                (
                    _formatting_assertion(
                        snapshot,
                        run_id,
                        DraftSection.EFFECTS,
                        TemplateFragmentId.MEASURED_RESULTS_LABEL,
                    ),
                    *effects_assertions,
                )
            )
        effects_content = _joined(effects_parts)
        blocks[DraftSection.EFFECTS] = (
            _user_block(
                snapshot,
                run_id,
                DraftSection.EFFECTS,
                effects_content,
                ("expected_effects", "performance_data"),
                tuple(structured_effect_assertions),
            )
            if effects_content
            else _missing_block(snapshot, run_id, DraftSection.EFFECTS)
        )

        synthesis = snapshot.inputs.synthesis_route.value
        if synthesis is not None and contains_uncertain_source_language(synthesis):
            raise DraftInputNotReadyError()
        example_assertions = _performance_assertions(snapshot, run_id, DraftSection.EXAMPLES)
        example_performance_content = _joined(assertion.text for assertion in example_assertions)
        examples_parts: list[str] = []
        structured_example_assertions: list[TechnicalAssertion] = []
        if synthesis is not None:
            examples_parts.extend(
                (
                    TEMPLATE_FRAGMENT_TEXT[TemplateFragmentId.CONFIRMED_PROCEDURE_LABEL],
                    synthesis,
                )
            )
            structured_example_assertions.extend(
                (
                    _formatting_assertion(
                        snapshot,
                        run_id,
                        DraftSection.EXAMPLES,
                        TemplateFragmentId.CONFIRMED_PROCEDURE_LABEL,
                    ),
                    *_source_assertions(
                        snapshot,
                        run_id,
                        DraftSection.EXAMPLES,
                        "synthesis_route",
                        synthesis,
                    ),
                )
            )
        if example_performance_content:
            examples_parts.extend(
                (
                    TEMPLATE_FRAGMENT_TEXT[TemplateFragmentId.MEASURED_RESULTS_LABEL],
                    example_performance_content,
                )
            )
            structured_example_assertions.extend(
                (
                    _formatting_assertion(
                        snapshot,
                        run_id,
                        DraftSection.EXAMPLES,
                        TemplateFragmentId.MEASURED_RESULTS_LABEL,
                    ),
                    *example_assertions,
                )
            )
        examples_content = _joined(examples_parts)
        blocks[DraftSection.EXAMPLES] = (
            _user_block(
                snapshot,
                run_id,
                DraftSection.EXAMPLES,
                examples_content,
                ("synthesis_route", "performance_data"),
                tuple(structured_example_assertions),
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
