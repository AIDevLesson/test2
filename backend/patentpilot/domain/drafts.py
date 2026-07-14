"""Draft, assertion and claim data-transfer contracts."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from patentpilot.domain.base import (
    MAX_ASSERTION_TEXT_LENGTH,
    MAX_ASSERTIONS_PER_BLOCK,
    MAX_CLAIM_TEXT_LENGTH,
    MAX_CLAIMS_PER_DRAFT,
    MAX_COLLECTION_LENGTH,
    MAX_DRAFT_AGGREGATE_NODES,
    MAX_DRAFT_AGGREGATE_REFERENCES,
    MAX_DRAFT_AGGREGATE_TEXT_LENGTH,
    MAX_LIMITATION_TEXT_LENGTH,
    MAX_LIMITATIONS_PER_CLAIM,
    MAX_TEXT_LENGTH,
    DomainModel,
    StrictPositiveInt,
    StrictSectionSequence,
    require_substantive_text,
)
from patentpilot.domain.enums import (
    AssertionKind,
    ClaimKind,
    Disposition,
    DocumentLanguage,
    DraftSection,
    InventionType,
    Jurisdiction,
    PriorArtStatus,
    ProvenanceStatus,
    ProviderKind,
    Strategy,
    TemplateFragmentId,
)
from patentpilot.domain.provenance import InputFieldReference, Provenance, SourceReference

MISSING_INPUT_MARKER = "[입력 필요]"
PRIOR_ART_NOTICE = "외부 선행기술 조사 미수행·사용자 입력 기반"
DRAFT_REVIEW_WARNING = "법률 검토 전 초안"

TEMPLATE_FRAGMENT_TEXT = {
    TemplateFragmentId.MISSING_INPUT: MISSING_INPUT_MARKER,
    TemplateFragmentId.PRIOR_ART_NOTICE: PRIOR_ART_NOTICE,
    TemplateFragmentId.DRAFT_REVIEW_WARNING: DRAFT_REVIEW_WARNING,
    TemplateFragmentId.TECHNICAL_FIELD_LABEL: "사용자 제공 기술분야",
    TemplateFragmentId.BACKGROUND_LABEL: "사용자 제공 배경기술",
    TemplateFragmentId.PROBLEM_LABEL: "사용자 제공 기술적 과제",
    TemplateFragmentId.INVENTION_IDEA_LABEL: "사용자 제공 발명 아이디어",
    TemplateFragmentId.SOLUTION_LABEL: "사용자 제공 해결수단",
    TemplateFragmentId.INVENTIVE_FEATURES_LABEL: "사용자 제공 핵심 발명 특징",
    TemplateFragmentId.REPRESENTATIVE_SMILES_LABEL: "사용자 제공 대표 구조 SMILES",
    TemplateFragmentId.EXPECTED_EFFECTS_LABEL: "사용자 기대 효과(실제 측정 결과 아님)",
    TemplateFragmentId.MEASURED_RESULTS_LABEL: "사용자 제공 실제 측정값",
    TemplateFragmentId.CONFIRMED_PROCEDURE_LABEL: "사용자 제공 실시예 절차",
    TemplateFragmentId.CLAIM_NEW_COMPOUND_SKELETON_LABEL: (
        "독립항 근거 골격(법률 문장화 전) — 발명 유형: 신규 화합물"
    ),
    TemplateFragmentId.CLAIM_SUBSTITUENT_SCOPE_SKELETON_LABEL: (
        "독립항 근거 골격(법률 문장화 전) — 발명 유형: 치환기 범위"
    ),
    TemplateFragmentId.CLAIM_COMPOSITION_SKELETON_LABEL: (
        "독립항 근거 골격(법률 문장화 전) — 발명 유형: 조성물"
    ),
    TemplateFragmentId.CLAIM_PERFORMANCE_IMPROVEMENT_SKELETON_LABEL: (
        "독립항 근거 골격(법률 문장화 전) — 발명 유형: 성능 개선"
    ),
}

CLAIM_TEMPLATE_FRAGMENT_BY_INVENTION_TYPE = {
    InventionType.NEW_COMPOUND: TemplateFragmentId.CLAIM_NEW_COMPOUND_SKELETON_LABEL,
    InventionType.SUBSTITUENT_SCOPE: (TemplateFragmentId.CLAIM_SUBSTITUENT_SCOPE_SKELETON_LABEL),
    InventionType.COMPOSITION: TemplateFragmentId.CLAIM_COMPOSITION_SKELETON_LABEL,
    InventionType.PERFORMANCE_IMPROVEMENT: (
        TemplateFragmentId.CLAIM_PERFORMANCE_IMPROVEMENT_SKELETON_LABEL
    ),
}

# APG-003 option 1: only structure-centered invention types use the supplied
# representative structure as an independent-claim limitation. Other types may
# still carry the validated structure in the specification and document image.
CLAIM_STRUCTURE_LIMITATION_TYPES = frozenset(
    {
        InventionType.NEW_COMPOUND,
        InventionType.SUBSTITUENT_SCOPE,
    }
)

SECTION_SEQUENCE = {
    DraftSection.INVENTION_TITLE: 1,
    DraftSection.TECHNICAL_FIELD: 2,
    DraftSection.BACKGROUND: 3,
    DraftSection.PROBLEM: 4,
    DraftSection.SOLUTION: 5,
    DraftSection.EFFECTS: 6,
    DraftSection.EXAMPLES: 7,
    DraftSection.CLAIMS: 8,
}


class TechnicalAssertion(DomainModel):
    assertion_id: UUID
    kind: AssertionKind
    text: str = Field(min_length=1, max_length=MAX_ASSERTION_TEXT_LENGTH)
    provenance: Provenance
    template_fragment_id: TemplateFragmentId | None = None
    dispositions: tuple[Disposition, ...] = Field(default=(), max_length=2)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        return require_substantive_text(value)

    @model_validator(mode="after")
    def validate_template_fragment(self) -> TechnicalAssertion:
        if self.kind is AssertionKind.FORMATTING:
            if self.provenance.status is not ProvenanceStatus.MODEL_SUGGESTED:
                raise ValueError("Formatting assertions must be model-suggested.")
            if self.template_fragment_id is None:
                raise ValueError("Formatting assertions require a versioned template fragment.")
            if self.text != TEMPLATE_FRAGMENT_TEXT[self.template_fragment_id]:
                raise ValueError("Formatting text must exactly match its versioned fragment.")
        elif self.template_fragment_id is not None:
            raise ValueError("Substantive assertions cannot use a formatting fragment ID.")
        return self


class ClaimLimitation(DomainModel):
    limitation_id: UUID
    text: str = Field(min_length=1, max_length=MAX_LIMITATION_TEXT_LENGTH)
    provenance: Provenance
    support_references: tuple[SourceReference, ...] = Field(
        default=(), max_length=MAX_COLLECTION_LENGTH
    )
    dispositions: tuple[Disposition, ...] = Field(default=(), max_length=2)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        return require_substantive_text(value)


class ClaimDraft(DomainModel):
    claim_id: UUID
    case_id: UUID
    snapshot_id: UUID
    run_id: UUID
    number: StrictPositiveInt
    kind: ClaimKind
    parent_number: StrictPositiveInt | None = None
    text: str = Field(min_length=1, max_length=MAX_CLAIM_TEXT_LENGTH)
    limitations: tuple[ClaimLimitation, ...] = Field(
        min_length=1, max_length=MAX_LIMITATIONS_PER_CLAIM
    )
    provenance: Provenance
    strategy: Literal[Strategy.REGISTRABILITY_FIRST] = Strategy.REGISTRABILITY_FIRST
    dispositions: tuple[Disposition, ...] = Field(default=(), max_length=2)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        return require_substantive_text(value)

    @model_validator(mode="after")
    def validate_parent_shape(self) -> ClaimDraft:
        if self.kind is ClaimKind.INDEPENDENT and self.parent_number is not None:
            raise ValueError("An independent claim cannot have a parent number.")
        if self.kind is ClaimKind.DEPENDENT and self.parent_number is None:
            raise ValueError("A dependent claim requires a parent number.")
        if self.parent_number is not None and self.parent_number >= self.number:
            raise ValueError("A dependent claim parent must be an earlier claim number.")
        if any(limitation.text not in self.text for limitation in self.limitations):
            raise ValueError("Each limitation must be an exact substring of the claim text.")
        return self


class DraftBlock(DomainModel):
    block_id: UUID
    case_id: UUID
    snapshot_id: UUID
    run_id: UUID
    section: DraftSection
    sequence: StrictSectionSequence
    content: str = Field(min_length=1, max_length=MAX_TEXT_LENGTH)
    provenance: Provenance
    dispositions: tuple[Disposition, ...] = Field(default=(), max_length=2)
    assertions: tuple[TechnicalAssertion, ...] = Field(
        default=(), max_length=MAX_ASSERTIONS_PER_BLOCK
    )

    @field_validator("content")
    @classmethod
    def validate_content_not_blank(cls, value: str) -> str:
        return require_substantive_text(value)

    @model_validator(mode="after")
    def validate_block_contract(self) -> DraftBlock:
        if self.sequence != SECTION_SEQUENCE[self.section]:
            raise ValueError("Draft section sequence is not canonical.")
        is_marker = self.content == MISSING_INPUT_MARKER
        is_missing = self.provenance.status is ProvenanceStatus.MISSING_INPUT
        if is_marker != is_missing:
            raise ValueError("Missing-input content and provenance must match exactly.")
        for assertion in self.assertions:
            if assertion.text not in self.content:
                raise ValueError("An assertion must be an exact substring of its block.")
        self._validate_reference_scope(self.provenance)
        for assertion in self.assertions:
            self._validate_reference_scope(assertion.provenance)
        return self

    def _validate_reference_scope(self, provenance: Provenance) -> None:
        for reference in provenance.source_references:
            if reference.case_id != self.case_id:
                raise ValueError("Draft provenance cannot cross case boundaries.")
            if (
                isinstance(reference, InputFieldReference)
                and reference.snapshot_id != self.snapshot_id
            ):
                raise ValueError("Draft provenance cannot cross snapshot boundaries.")


class DraftBundle(DomainModel):
    schema_version: Literal["draft-v1"] = "draft-v1"
    case_id: UUID
    snapshot_id: UUID
    run_id: UUID
    jurisdiction: Literal[Jurisdiction.KR] = Jurisdiction.KR
    document_language: Literal[DocumentLanguage.KO] = DocumentLanguage.KO
    strategy: Literal[Strategy.REGISTRABILITY_FIRST] = Strategy.REGISTRABILITY_FIRST
    provider: Literal[ProviderKind.MOCK] = ProviderKind.MOCK
    invention_type: InventionType
    prior_art_status: Literal[PriorArtStatus.NOT_SEARCHED] = PriorArtStatus.NOT_SEARCHED
    prior_art_notice: Literal["외부 선행기술 조사 미수행·사용자 입력 기반"] = (
        "외부 선행기술 조사 미수행·사용자 입력 기반"
    )
    draft_warning: Literal["법률 검토 전 초안"] = "법률 검토 전 초안"
    generation_input_references: tuple[InputFieldReference, ...] = Field(
        min_length=6, max_length=MAX_COLLECTION_LENGTH + 5
    )
    blocks: tuple[DraftBlock, ...] = Field(min_length=8, max_length=8)
    claims: tuple[ClaimDraft, ...] = Field(default=(), max_length=MAX_CLAIMS_PER_DRAFT)

    @model_validator(mode="after")
    def validate_aggregate_shape(self) -> DraftBundle:
        expected_sections = tuple(SECTION_SEQUENCE)
        if tuple(block.section for block in self.blocks) != expected_sections:
            raise ValueError(
                "A draft must contain each canonical section exactly once and in order."
            )
        assertions = tuple(assertion for block in self.blocks for assertion in block.assertions)
        limitations = tuple(limitation for claim in self.claims for limitation in claim.limitations)
        identity_groups = (
            tuple(block.block_id for block in self.blocks),
            tuple(assertion.assertion_id for assertion in assertions),
            tuple(claim.claim_id for claim in self.claims),
            tuple(claim.number for claim in self.claims),
            tuple(limitation.limitation_id for limitation in limitations),
        )
        if any(len(values) != len(set(values)) for values in identity_groups):
            raise ValueError("Draft aggregate identities and claim numbers must be unique.")
        if len(self.generation_input_references) != len(set(self.generation_input_references)):
            raise ValueError("Generation input references must be unique.")

        aggregate_text_length = (
            sum(len(block.content) for block in self.blocks)
            + sum(len(assertion.text) for assertion in assertions)
            + sum(len(claim.text) for claim in self.claims)
            + sum(len(limitation.text) for limitation in limitations)
        )
        aggregate_node_count = (
            len(self.blocks) + len(assertions) + len(self.claims) + len(limitations)
        )
        aggregate_reference_count = len(self.generation_input_references)
        aggregate_reference_count += sum(
            len(block.provenance.source_references) for block in self.blocks
        )
        aggregate_reference_count += sum(
            len(assertion.provenance.source_references) for assertion in assertions
        )
        aggregate_reference_count += sum(
            len(claim.provenance.source_references) for claim in self.claims
        )
        aggregate_reference_count += sum(
            len(limitation.provenance.source_references) + len(limitation.support_references)
            for limitation in limitations
        )
        if (
            aggregate_text_length > MAX_DRAFT_AGGREGATE_TEXT_LENGTH
            or aggregate_node_count > MAX_DRAFT_AGGREGATE_NODES
            or aggregate_reference_count > MAX_DRAFT_AGGREGATE_REFERENCES
        ):
            raise ValueError("Draft aggregate exceeds the bounded validation budget.")
        for block in self.blocks:
            if (block.case_id, block.snapshot_id, block.run_id) != (
                self.case_id,
                self.snapshot_id,
                self.run_id,
            ):
                raise ValueError("Draft blocks must belong to the aggregate scope.")
        for claim in self.claims:
            if (claim.case_id, claim.snapshot_id, claim.run_id) != (
                self.case_id,
                self.snapshot_id,
                self.run_id,
            ):
                raise ValueError("Claims must belong to the aggregate scope.")
            self._validate_reference_scope(claim.provenance)
            for limitation in claim.limitations:
                self._validate_reference_scope(limitation.provenance)
                for reference in limitation.support_references:
                    self._validate_reference(reference)
        for reference in self.generation_input_references:
            self._validate_reference(reference)
        claims_block = self.blocks[-1]
        if self.claims and claims_block.content == MISSING_INPUT_MARKER:
            raise ValueError("A populated claim list cannot use a missing-input claims block.")
        if any(claim.text not in claims_block.content for claim in self.claims):
            raise ValueError("Every claim text must appear in the claims block.")
        return self

    def _validate_reference_scope(self, provenance: Provenance) -> None:
        for reference in provenance.source_references:
            self._validate_reference(reference)

    def _validate_reference(self, reference: SourceReference) -> None:
        if reference.case_id != self.case_id:
            raise ValueError("Claim and metadata references cannot cross case boundaries.")
        if isinstance(reference, InputFieldReference) and reference.snapshot_id != self.snapshot_id:
            raise ValueError("Claim and metadata references cannot cross snapshot boundaries.")
