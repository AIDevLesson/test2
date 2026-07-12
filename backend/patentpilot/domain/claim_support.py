"""Fail-closed claim dependency and terminal support validation."""

from __future__ import annotations

from patentpilot.domain.drafts import DraftBundle
from patentpilot.domain.enums import ClaimKind, Disposition, ProvenanceStatus
from patentpilot.domain.findings import ValidationFinding, blocking_finding
from patentpilot.domain.inputs import InputSnapshot
from patentpilot.domain.provenance import InputFieldReference


def _claim_finding(snapshot: InputSnapshot, *, field_path: str, code: str) -> ValidationFinding:
    return blocking_finding(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        rule_id="VAL-CLAIM-001",
        field_path=field_path,
        code=code,
        message_key="claim_support_invalid",
    )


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

    claims_by_number = {claim.number: claim for claim in bundle.claims}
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

    return tuple(findings[key] for key in sorted(findings))
