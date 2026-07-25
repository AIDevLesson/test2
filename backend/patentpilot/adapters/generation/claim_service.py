"""Conservative claims derived only from exact immutable input fields."""

from __future__ import annotations

import re
from uuid import NAMESPACE_URL, UUID, uuid5

from patentpilot.domain import (
    AssertionKind,
    ClaimDraft,
    ClaimKind,
    ClaimLimitation,
    Disposition,
    DraftBlock,
    DraftBundle,
    DraftSection,
    InputFieldReference,
    InputSnapshot,
    Provenance,
    ProvenanceStatus,
    TechnicalAssertion,
    TemplateFragmentId,
    ValidStructureAssessment,
    grounded_assertion_kinds,
    split_grounded_clauses,
    validate_anti_fabrication,
    validate_claim_support,
    validate_generation_readiness,
)
from patentpilot.domain.base import (
    MAX_ASSERTIONS_PER_BLOCK,
    MAX_INVENTIVE_FEATURES_FOR_CLAIM_DRAFT,
)
from patentpilot.domain.drafts import (
    CLAIM_STRUCTURE_LIMITATION_TYPES,
    CLAIM_TEMPLATE_FRAGMENT_BY_INVENTION_TYPE,
    TEMPLATE_FRAGMENT_TEXT,
)
from patentpilot.domain.generation_versions import (
    CLAIM_TEMPLATE_VERSION_V2,
    CURRENT_GENERATION_VERSION_MANIFEST,
)
from patentpilot.domain.rules import StructureAssessmentResolver
from patentpilot.ports.generation import DraftInputNotReadyError, UnsafeDraftError

CLAIM_TEMPLATE_VERSION = CLAIM_TEMPLATE_VERSION_V2


def _id(snapshot: InputSnapshot, run_id: UUID, role: str) -> UUID:
    return uuid5(
        NAMESPACE_URL,
        f"patentpilot:{CLAIM_TEMPLATE_VERSION}:{snapshot.case_id}:{snapshot.snapshot_id}:{run_id}:{role}",
    )


def _field_reference(
    snapshot: InputSnapshot, field_name: str, index: int | None = None
) -> InputFieldReference:
    input_value = getattr(snapshot.inputs, field_name)
    references = tuple(
        reference
        for reference in input_value.provenance.source_references
        if isinstance(reference, InputFieldReference)
    )
    reference = (
        references[index]
        if index is not None and index < len(references)
        else (references[0] if index is None and len(references) == 1 else None)
    )
    if reference is None or not snapshot.reference_is_current(reference):
        raise DraftInputNotReadyError()
    return reference


def _limitation(
    snapshot: InputSnapshot,
    run_id: UUID,
    *,
    role: str,
    text: str,
    reference: InputFieldReference,
) -> ClaimLimitation:
    provenance = Provenance(
        status=ProvenanceStatus.USER_CONFIRMED,
        source_references=(reference,),
    )
    return ClaimLimitation(
        limitation_id=_id(snapshot, run_id, f"limitation:{role}"),
        text=text,
        provenance=provenance,
        support_references=(reference,),
        dispositions=(Disposition.USER_CONFIRMATION_REQUIRED,),
    )


def _formatting_assertion(
    snapshot: InputSnapshot,
    run_id: UUID,
    *,
    fragment_id: TemplateFragmentId,
) -> TechnicalAssertion:
    return TechnicalAssertion(
        assertion_id=_id(snapshot, run_id, f"claim-format:{fragment_id.value}"),
        kind=AssertionKind.FORMATTING,
        text=TEMPLATE_FRAGMENT_TEXT[fragment_id],
        provenance=Provenance(status=ProvenanceStatus.MODEL_SUGGESTED),
        template_fragment_id=fragment_id,
    )


def _normalized_limitation(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


class ConservativeClaimService:
    version_manifest = CURRENT_GENERATION_VERSION_MANIFEST

    def populate(
        self,
        snapshot: InputSnapshot,
        bundle: DraftBundle,
        *,
        structure_assessment: ValidStructureAssessment | None = None,
        structure_assessment_resolver: StructureAssessmentResolver | None = None,
    ) -> DraftBundle:
        snapshot = InputSnapshot.model_validate(snapshot)
        bundle = DraftBundle.model_validate(bundle)
        readiness = validate_generation_readiness(
            snapshot,
            structure_assessment,
            structure_assessment_resolver=structure_assessment_resolver,
        )
        if (
            not readiness.can_generate
            or bundle.case_id != snapshot.case_id
            or bundle.snapshot_id != snapshot.snapshot_id
            or bundle.claims
        ):
            raise DraftInputNotReadyError()

        solution = snapshot.inputs.solution.value
        features = snapshot.inputs.inventive_features.value or ()
        if (
            solution is None
            or not features
            or len(features) > MAX_INVENTIVE_FEATURES_FOR_CLAIM_DRAFT
        ):
            raise DraftInputNotReadyError()

        solution_reference = _field_reference(snapshot, "solution")
        independent_limitations = [
            _limitation(
                snapshot,
                bundle.run_id,
                role="solution",
                text=solution,
                reference=solution_reference,
            )
        ]
        smiles = snapshot.inputs.representative_smiles.value
        include_structure_limitation = (
            smiles is not None and bundle.invention_type in CLAIM_STRUCTURE_LIMITATION_TYPES
        )
        scope_text = (
            solution,
            *features,
            *((smiles,) if include_structure_limitation else ()),
        )
        if len({_normalized_limitation(item) for item in scope_text}) != len(scope_text):
            raise DraftInputNotReadyError()
        if include_structure_limitation and smiles is not None:
            independent_limitations.append(
                _limitation(
                    snapshot,
                    bundle.run_id,
                    role="representative_smiles",
                    text=smiles,
                    reference=_field_reference(snapshot, "representative_smiles"),
                )
            )
        claim_fragment_id = CLAIM_TEMPLATE_FRAGMENT_BY_INVENTION_TYPE[bundle.invention_type]
        independent_text = "\n".join(
            (
                TEMPLATE_FRAGMENT_TEXT[claim_fragment_id],
                *(limitation.text for limitation in independent_limitations),
            )
        )
        review_provenance = Provenance(
            status=ProvenanceStatus.NEEDS_REVIEW,
            source_references=tuple(
                reference
                for limitation in independent_limitations
                for reference in limitation.support_references
            ),
        )
        claims = [
            ClaimDraft(
                claim_id=_id(snapshot, bundle.run_id, "claim:1"),
                case_id=snapshot.case_id,
                snapshot_id=snapshot.snapshot_id,
                run_id=bundle.run_id,
                number=1,
                kind=ClaimKind.INDEPENDENT,
                text=independent_text,
                limitations=tuple(independent_limitations),
                provenance=review_provenance,
                dispositions=(Disposition.USER_CONFIRMATION_REQUIRED,),
            )
        ]
        for index, feature in enumerate(features):
            number = index + 2
            limitation = _limitation(
                snapshot,
                bundle.run_id,
                role=f"feature:{index}",
                text=feature,
                reference=_field_reference(snapshot, "inventive_features", index),
            )
            claims.append(
                ClaimDraft(
                    claim_id=_id(snapshot, bundle.run_id, f"claim:{number}"),
                    case_id=snapshot.case_id,
                    snapshot_id=snapshot.snapshot_id,
                    run_id=bundle.run_id,
                    number=number,
                    kind=ClaimKind.DEPENDENT,
                    parent_number=1,
                    text=feature,
                    limitations=(limitation,),
                    provenance=Provenance(
                        status=ProvenanceStatus.NEEDS_REVIEW,
                        source_references=(limitation.support_references[0],),
                    ),
                    dispositions=(Disposition.USER_CONFIRMATION_REQUIRED,),
                )
            )

        all_references = tuple(
            reference
            for claim in claims
            for limitation in claim.limitations
            for reference in limitation.support_references
        )
        limitations = tuple(limitation for claim in claims for limitation in claim.limitations)
        assertions = (
            _formatting_assertion(
                snapshot,
                bundle.run_id,
                fragment_id=claim_fragment_id,
            ),
            *(
                TechnicalAssertion(
                    assertion_id=_id(
                        snapshot,
                        bundle.run_id,
                        "claim-assertion:"
                        f"{limitation_index}:{clause_index}:{kind_index}:{kind.value}",
                    ),
                    kind=kind,
                    text=clause,
                    provenance=limitation.provenance,
                )
                for limitation_index, limitation in enumerate(limitations)
                for clause_index, clause in enumerate(split_grounded_clauses(limitation.text))
                for kind_index, kind in enumerate(grounded_assertion_kinds(clause))
            ),
        )
        if len(assertions) > MAX_ASSERTIONS_PER_BLOCK:
            raise DraftInputNotReadyError()
        claims_content = "\n\n".join(claim.text for claim in claims)
        claims_block = DraftBlock(
            block_id=bundle.blocks[-1].block_id,
            case_id=snapshot.case_id,
            snapshot_id=snapshot.snapshot_id,
            run_id=bundle.run_id,
            section=DraftSection.CLAIMS,
            sequence=8,
            content=claims_content,
            provenance=Provenance(
                status=ProvenanceStatus.NEEDS_REVIEW,
                source_references=all_references,
            ),
            dispositions=(Disposition.USER_CONFIRMATION_REQUIRED,),
            assertions=assertions,
        )
        populated = DraftBundle(
            case_id=bundle.case_id,
            snapshot_id=bundle.snapshot_id,
            run_id=bundle.run_id,
            invention_type=bundle.invention_type,
            generation_input_references=bundle.generation_input_references,
            blocks=(*bundle.blocks[:-1], claims_block),
            claims=tuple(claims),
        )
        findings = (
            *validate_claim_support(snapshot, populated),
            *validate_anti_fabrication(snapshot, populated),
        )
        if findings:
            raise UnsafeDraftError(tuple(sorted({finding.code for finding in findings})))
        return populated
