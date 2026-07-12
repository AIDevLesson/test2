from __future__ import annotations

from collections.abc import Callable

from patentpilot.adapters.chemistry import RdkitChemistryService
from patentpilot.domain.base import value_sha256
from patentpilot.domain.enums import ProvenanceStatus
from patentpilot.domain.inputs import InputSnapshot, InputValue
from patentpilot.domain.provenance import InputFieldReference, Provenance
from patentpilot.domain.rules import validate_generation_readiness
from patentpilot.domain.structures import (
    STRUCTURE_SOURCE_FIELD_PATH,
    NonValidStructureAssessment,
    StructureAssessmentOutcome,
    StructureFailureCode,
    ValidStructureAssessment,
)

SnapshotFactory = Callable[..., InputSnapshot]


def test_assessment_binds_exact_current_snapshot_field(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    snapshot = chemistry_snapshot_factory("OCC")
    result = chemistry_service.assess(snapshot)

    assert isinstance(result, ValidStructureAssessment)
    assert result.case_id == snapshot.case_id
    assert result.snapshot_id == snapshot.snapshot_id
    assert result.source_reference.field_path == STRUCTURE_SOURCE_FIELD_PATH
    assert result.source_reference.value_sha256 == value_sha256("OCC")
    assert snapshot.reference_is_current(result.source_reference)


def test_constructed_stale_source_reference_fails_closed_with_expected_binding(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    snapshot = chemistry_snapshot_factory("CCO")
    stale_reference = InputFieldReference(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        field_path=STRUCTURE_SOURCE_FIELD_PATH,
        value_sha256="0" * 64,
    )
    stale_input = InputValue[str](
        value="CCO",
        provenance=Provenance(
            status=ProvenanceStatus.USER_CONFIRMED,
            source_references=(stale_reference,),
        ),
    )
    malformed_inputs = type(snapshot.inputs).model_construct(
        **{
            **snapshot.inputs.__dict__,
            "representative_smiles": stale_input,
        }
    )
    malformed_snapshot = InputSnapshot.model_construct(
        **{
            **snapshot.__dict__,
            "inputs": malformed_inputs,
        }
    )

    result = chemistry_service.assess(malformed_snapshot)

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.FAILED
    assert result.code is StructureFailureCode.SOURCE_BINDING_MISMATCH
    assert result.source_reference.value_sha256 == value_sha256("CCO")
    assert result.source_reference != stale_reference

    readiness = validate_generation_readiness(malformed_snapshot, result)
    assert "STRUCTURE_ASSESSMENT_MISMATCH" in {finding.code for finding in readiness.findings}
