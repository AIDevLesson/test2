"""Replay-only v1 claim shape validation plus current non-negotiable safety rules."""

from __future__ import annotations

from patentpilot.domain import (
    ClaimKind,
    DraftBundle,
    InputSnapshot,
    ValidationFinding,
    validate_claim_support,
)
from patentpilot.domain.findings import blocking_finding

_V2_SHAPE_ONLY_FINDINGS = frozenset(
    {
        "CLAIM_TEXT_COMPOSITION_INVALID",
        "CLAIM_BLOCK_CONTENT_MISMATCH",
    }
)


def _finding(snapshot: InputSnapshot, *, field_path: str, code: str) -> ValidationFinding:
    return blocking_finding(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        rule_id="VAL-CLAIM-LEGACY-001",
        field_path=field_path,
        code=code,
        message_key="claim_support_invalid",
    )


def validate_legacy_claim_support(
    snapshot: InputSnapshot,
    bundle: DraftBundle,
) -> tuple[ValidationFinding, ...]:
    """Validate exact v1 formatting without relaxing source or structure safety.

    V1 formatting differs from v2, but specification support, exact immutable
    input support, dependency, provenance, current structure-role policy and all
    anti-fabrication checks remain mandatory. Historical output that cannot meet
    those rules is blocked instead of being silently upgraded.
    """

    snapshot = InputSnapshot.model_validate(snapshot)
    bundle = DraftBundle.model_validate(bundle)
    findings = {
        (finding.field_path, finding.code): finding
        for finding in validate_claim_support(snapshot, bundle)
        if finding.code not in _V2_SHAPE_ONLY_FINDINGS
    }

    for index, claim in enumerate(bundle.claims):
        limitation_text = tuple(limitation.text for limitation in claim.limitations)
        expected_text = (
            "; ".join(limitation_text)
            if claim.kind is ClaimKind.INDEPENDENT
            else "\n".join(limitation_text)
        )
        if claim.text != expected_text:
            finding = _finding(
                snapshot,
                field_path=f"/claims/{index}/text",
                code="CLAIM_TEXT_COMPOSITION_INVALID",
            )
            findings[(finding.field_path, finding.code)] = finding

    expected_content = "\n".join(claim.text for claim in bundle.claims)
    if bundle.claims and bundle.blocks[-1].content != expected_content:
        finding = _finding(
            snapshot,
            field_path="/blocks/7/content",
            code="CLAIM_BLOCK_CONTENT_MISMATCH",
        )
        findings[(finding.field_path, finding.code)] = finding

    return tuple(findings[key] for key in sorted(findings))
