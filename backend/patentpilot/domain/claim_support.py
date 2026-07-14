"""Fail-closed claim dependency and terminal support validation."""

from __future__ import annotations

from collections import Counter

from patentpilot.domain.anti_fabrication import grounded_assertion_kinds, split_grounded_clauses
from patentpilot.domain.drafts import (
    CLAIM_STRUCTURE_LIMITATION_TYPES,
    CLAIM_TEMPLATE_FRAGMENT_BY_INVENTION_TYPE,
    TEMPLATE_FRAGMENT_TEXT,
    ClaimDraft,
    DraftBundle,
)
from patentpilot.domain.enums import ClaimKind, Disposition, DraftSection, ProvenanceStatus
from patentpilot.domain.findings import ValidationFinding, blocking_finding
from patentpilot.domain.inputs import InputSnapshot
from patentpilot.domain.provenance import InputFieldReference
from patentpilot.domain.structures import STRUCTURE_SOURCE_FIELD_PATH


def _claim_finding(snapshot: InputSnapshot, *, field_path: str, code: str) -> ValidationFinding:
    return blocking_finding(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        rule_id="VAL-CLAIM-001",
        field_path=field_path,
        code=code,
        message_key="claim_support_invalid",
    )


def _expected_claim_text(bundle: DraftBundle, claim: ClaimDraft) -> str:
    limitation_text = tuple(limitation.text for limitation in claim.limitations)
    if claim.kind is ClaimKind.DEPENDENT:
        return "\n".join(limitation_text)
    fragment_id = CLAIM_TEMPLATE_FRAGMENT_BY_INVENTION_TYPE[bundle.invention_type]
    return "\n".join((TEMPLATE_FRAGMENT_TEXT[fragment_id], *limitation_text))


def _structure_references(references: tuple[object, ...]) -> tuple[InputFieldReference, ...]:
    return tuple(
        reference
        for reference in references
        if isinstance(reference, InputFieldReference)
        and reference.field_path == STRUCTURE_SOURCE_FIELD_PATH
    )


def _structure_specification_is_valid(snapshot: InputSnapshot, bundle: DraftBundle) -> bool:
    """Require the exact current structure source in one non-claim specification block."""

    try:
        structure_reference = snapshot.representative_smiles_reference()
    except ValueError:
        return False

    specification_blocks = tuple(
        block for block in bundle.blocks if block.section is not DraftSection.CLAIMS
    )
    referenced_blocks = tuple(
        block
        for block in specification_blocks
        if _structure_references(tuple(block.provenance.source_references))
    )
    referenced_assertions = tuple(
        (block, assertion)
        for block in specification_blocks
        for assertion in block.assertions
        if _structure_references(tuple(assertion.provenance.source_references))
    )

    if structure_reference is None:
        return not referenced_blocks and not referenced_assertions

    structure_value = snapshot.inputs.representative_smiles.value
    if not isinstance(structure_value, str):
        return False
    if len(referenced_blocks) != 1 or len(referenced_assertions) != 1:
        return False

    block = referenced_blocks[0]
    assertion_block, assertion = referenced_assertions[0]
    return (
        block.section is DraftSection.SOLUTION
        and assertion_block.block_id == block.block_id
        and structure_value in block.content
        and assertion.text == structure_value
        and assertion.provenance.status is ProvenanceStatus.USER_CONFIRMED
        and _structure_references(tuple(block.provenance.source_references))
        == (structure_reference,)
        and _structure_references(tuple(assertion.provenance.source_references))
        == (structure_reference,)
    )


def _structure_policy_is_valid(bundle: DraftBundle) -> bool:
    structure_limitations = tuple(
        (claim_index, limitation_index, limitation)
        for claim_index, claim in enumerate(bundle.claims)
        for limitation_index, limitation in enumerate(claim.limitations)
        if _structure_references(tuple(limitation.support_references))
    )
    claims_block = bundle.blocks[-1]

    if bundle.invention_type not in CLAIM_STRUCTURE_LIMITATION_TYPES:
        claim_scope_reference_groups = (
            *(
                tuple(limitation.support_references)
                for claim in bundle.claims
                for limitation in claim.limitations
            ),
            *(
                tuple(limitation.provenance.source_references)
                for claim in bundle.claims
                for limitation in claim.limitations
            ),
            *(tuple(claim.provenance.source_references) for claim in bundle.claims),
            tuple(claims_block.provenance.source_references),
            *(
                tuple(assertion.provenance.source_references)
                for assertion in claims_block.assertions
            ),
        )
        return not any(
            _structure_references(references) for references in claim_scope_reference_groups
        )

    if len(structure_limitations) != 1:
        return False
    claim_index, limitation_index, limitation = structure_limitations[0]
    if (
        claim_index != 0
        or not bundle.claims
        or bundle.claims[0].number != 1
        or bundle.claims[0].kind is not ClaimKind.INDEPENDENT
        or len(limitation.support_references) != 1
    ):
        return False
    structure_reference = limitation.support_references[0]
    if not isinstance(structure_reference, InputFieldReference):
        return False

    for current_claim_index, claim in enumerate(bundle.claims):
        expected = (structure_reference,) if current_claim_index == 0 else ()
        if _structure_references(tuple(claim.provenance.source_references)) != expected:
            return False
        for current_limitation_index, current_limitation in enumerate(claim.limitations):
            current_expected = (
                (structure_reference,)
                if current_claim_index == claim_index
                and current_limitation_index == limitation_index
                else ()
            )
            if (
                _structure_references(tuple(current_limitation.support_references))
                != current_expected
                or _structure_references(tuple(current_limitation.provenance.source_references))
                != current_expected
            ):
                return False

    if _structure_references(tuple(claims_block.provenance.source_references)) != (
        structure_reference,
    ):
        return False

    expected_assertions = Counter(
        (kind, clause, (structure_reference,))
        for clause in split_grounded_clauses(limitation.text)
        for kind in grounded_assertion_kinds(clause)
    )
    actual_assertions = Counter(
        (
            assertion.kind,
            assertion.text,
            _structure_references(tuple(assertion.provenance.source_references)),
        )
        for assertion in claims_block.assertions
        if _structure_references(tuple(assertion.provenance.source_references))
    )
    return actual_assertions == expected_assertions


def validate_claim_support(
    snapshot: InputSnapshot, bundle: DraftBundle
) -> tuple[ValidationFinding, ...]:
    """Require every limitation to terminate at an exact current input source."""

    snapshot = InputSnapshot.model_validate(snapshot)
    bundle = DraftBundle.model_validate(bundle)
    findings: dict[tuple[str, str], ValidationFinding] = {}

    if bundle.case_id != snapshot.case_id or bundle.snapshot_id != snapshot.snapshot_id:
        finding = _claim_finding(
            snapshot,
            field_path="/claims",
            code="CLAIM_SCOPE_MISMATCH",
        )
        return (finding,)

    if not _structure_specification_is_valid(snapshot, bundle):
        finding = _claim_finding(
            snapshot,
            field_path="/blocks",
            code="STRUCTURE_SPECIFICATION_SUPPORT_INVALID",
        )
        findings[(finding.field_path, finding.code)] = finding

    if not _structure_policy_is_valid(bundle):
        finding = _claim_finding(
            snapshot,
            field_path="/claims",
            code="CLAIM_STRUCTURE_PLACEMENT_INVALID",
        )
        findings[(finding.field_path, finding.code)] = finding

    claims_by_number = {claim.number: claim for claim in bundle.claims}
    specification_assertions = tuple(
        assertion for block in bundle.blocks[:-1] for assertion in block.assertions
    )
    expected_numbers = tuple(range(1, len(bundle.claims) + 1))
    actual_numbers = tuple(claim.number for claim in bundle.claims)
    if not bundle.claims or actual_numbers != expected_numbers:
        finding = _claim_finding(
            snapshot,
            field_path="/claims",
            code="CLAIM_NUMBER_SEQUENCE_INVALID",
        )
        findings[(finding.field_path, finding.code)] = finding

    for index, claim in enumerate(bundle.claims):
        claim_path = f"/claims/{index}"
        parent = claim.parent_number
        parent_invalid = (
            (claim.kind is ClaimKind.INDEPENDENT and parent is not None)
            or (claim.kind is ClaimKind.DEPENDENT and parent not in claims_by_number)
            or (parent is not None and parent >= claim.number)
        )
        if parent_invalid:
            finding = _claim_finding(
                snapshot,
                field_path=f"{claim_path}/parent_number",
                code="CLAIM_PARENT_INVALID",
            )
            findings[(finding.field_path, finding.code)] = finding

        if claim.text != _expected_claim_text(bundle, claim):
            finding = _claim_finding(
                snapshot,
                field_path=f"{claim_path}/text",
                code="CLAIM_TEXT_COMPOSITION_INVALID",
            )
            findings[(finding.field_path, finding.code)] = finding

        if (
            claim.provenance.status is not ProvenanceStatus.NEEDS_REVIEW
            or Disposition.USER_CONFIRMATION_REQUIRED not in claim.dispositions
        ):
            finding = _claim_finding(
                snapshot,
                field_path=f"{claim_path}/provenance",
                code="CLAIM_REVIEW_STATE_INVALID",
            )
            findings[(finding.field_path, finding.code)] = finding

        expected_claim_references = tuple(
            reference
            for limitation in claim.limitations
            for reference in limitation.support_references
        )
        if tuple(claim.provenance.source_references) != expected_claim_references:
            finding = _claim_finding(
                snapshot,
                field_path=f"{claim_path}/provenance",
                code="CLAIM_PROVENANCE_MISMATCH",
            )
            findings[(finding.field_path, finding.code)] = finding

        for limitation_index, limitation in enumerate(claim.limitations):
            limitation_path = f"{claim_path}/limitations/{limitation_index}"
            references = limitation.support_references
            provenance_references = limitation.provenance.source_references
            valid = (
                limitation.provenance.status is ProvenanceStatus.USER_CONFIRMED
                and bool(references)
                and tuple(references) == tuple(provenance_references)
                and all(isinstance(reference, InputFieldReference) for reference in references)
            )
            if valid:
                for reference in references:
                    if not isinstance(reference, InputFieldReference):
                        valid = False
                        break
                    value = snapshot.value_for_reference(reference)
                    if (
                        not snapshot.reference_is_current(reference)
                        or not isinstance(value, str)
                        or value != limitation.text
                    ):
                        valid = False
                        break
            if not valid:
                finding = _claim_finding(
                    snapshot,
                    field_path=f"{limitation_path}/support_references",
                    code="CLAIM_TERMINAL_SUPPORT_INVALID",
                )
                findings[(finding.field_path, finding.code)] = finding
                continue

            clauses = split_grounded_clauses(limitation.text)
            has_specification_support = bool(clauses) and all(
                any(
                    assertion.text == clause
                    and tuple(assertion.provenance.source_references) == tuple(references)
                    for assertion in specification_assertions
                )
                for clause in clauses
            )
            if not has_specification_support:
                finding = _claim_finding(
                    snapshot,
                    field_path=f"{limitation_path}/support_references",
                    code="CLAIM_SPECIFICATION_SUPPORT_MISSING",
                )
                findings[(finding.field_path, finding.code)] = finding

    expected_claims_content = "\n\n".join(claim.text for claim in bundle.claims)
    if bundle.claims and bundle.blocks[-1].content != expected_claims_content:
        finding = _claim_finding(
            snapshot,
            field_path="/blocks/7/content",
            code="CLAIM_BLOCK_CONTENT_MISMATCH",
        )
        findings[(finding.field_path, finding.code)] = finding

    expected_block_references = tuple(
        reference
        for claim in bundle.claims
        for limitation in claim.limitations
        for reference in limitation.support_references
    )
    if bundle.claims and tuple(bundle.blocks[-1].provenance.source_references) != (
        expected_block_references
    ):
        finding = _claim_finding(
            snapshot,
            field_path="/blocks/7/provenance",
            code="CLAIM_BLOCK_PROVENANCE_MISMATCH",
        )
        findings[(finding.field_path, finding.code)] = finding

    return tuple(findings[key] for key in sorted(findings))
