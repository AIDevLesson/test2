from __future__ import annotations

from collections.abc import Callable

import pytest
from patentpilot.adapters.chemistry import RdkitChemistryService
from patentpilot.domain.inputs import InputSnapshot
from patentpilot.domain.rules import validate_generation_readiness
from patentpilot.domain.structures import (
    NonValidStructureAssessment,
    StructureAssessmentOutcome,
    StructureFailureCode,
    ValidStructureAssessment,
)
from patentpilot.ports.chemistry import ChemistryService

SnapshotFactory = Callable[..., InputSnapshot]


def _valid(
    service: RdkitChemistryService,
    snapshot_factory: SnapshotFactory,
    smiles: str,
) -> ValidStructureAssessment:
    result = service.assess(snapshot_factory(smiles))
    assert isinstance(result, ValidStructureAssessment)
    return result


def test_service_satisfies_the_rdkit_free_port(
    chemistry_service: RdkitChemistryService,
) -> None:
    port: ChemistryService = chemistry_service
    assert port is chemistry_service


def test_missing_representative_smiles_has_no_assessment(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    assert chemistry_service.assess(chemistry_snapshot_factory(None)) is None


@pytest.mark.parametrize(
    ("smiles", "canonical"),
    (
        ("CCO", "CCO"),
        ("OCC", "CCO"),
        ("c1ccccc1", "c1ccccc1"),
        ("c1ccc(cc1)c2ccccc2", "c1ccc(-c2ccccc2)cc1"),
        ("c1ccc2[nH]c3ccccc3c2c1", "c1ccc2c(c1)[nH]c1ccccc12"),
        ("N(c1ccccc1)(c2ccccc2)c3ccccc3", "c1ccc(N(c2ccccc2)c2ccccc2)cc1"),
        ("F/C=C/F", "F/C=C/F"),
        ("C[C@H](F)Cl", "C[C@H](F)Cl"),
        ("[13CH4]", "[13CH4]"),
    ),
)
def test_valid_public_synthetic_structures_are_canonicalized_exactly(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    smiles: str,
    canonical: str,
) -> None:
    result = _valid(chemistry_service, chemistry_snapshot_factory, smiles)

    assert result.outcome is StructureAssessmentOutcome.VALID
    assert result.canonical_isomeric_smiles == canonical
    assert result.component_count == 1
    assert result.atom_count >= 1
    assert result.tool_version == "2026.03.3"
    assert "canonical_isomeric_smiles" not in repr(result)


def test_canonical_aliases_share_identity_but_not_source_hash(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    ethanol = _valid(chemistry_service, chemistry_snapshot_factory, "CCO")
    reversed_ethanol = _valid(chemistry_service, chemistry_snapshot_factory, "OCC")

    assert ethanol.canonical_isomeric_smiles == reversed_ethanol.canonical_isomeric_smiles
    assert ethanol.canonical_sha256 == reversed_ethanol.canonical_sha256
    assert ethanol.structure_key_sha256 == reversed_ethanol.structure_key_sha256
    assert ethanol.source_reference.value_sha256 != reversed_ethanol.source_reference.value_sha256


def test_stereoisomers_and_known_isotope_keep_distinct_identities(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    clockwise = _valid(chemistry_service, chemistry_snapshot_factory, "C[C@H](F)Cl")
    anticlockwise = _valid(chemistry_service, chemistry_snapshot_factory, "C[C@@H](F)Cl")
    ordinary_methane = _valid(chemistry_service, chemistry_snapshot_factory, "C")
    carbon_13_methane = _valid(chemistry_service, chemistry_snapshot_factory, "[13CH4]")

    assert clockwise.structure_key_sha256 != anticlockwise.structure_key_sha256
    assert ordinary_methane.structure_key_sha256 != carbon_13_methane.structure_key_sha256


@pytest.mark.parametrize(
    ("smiles", "code"),
    (
        ("C1CC", StructureFailureCode.SMILES_PARSE_FAILED),
        ("C(C)(C)(C)(C)C", StructureFailureCode.SMILES_SANITIZATION_FAILED),
    ),
)
def test_parse_and_sanitization_failures_are_static(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    smiles: str,
    code: StructureFailureCode,
) -> None:
    result = chemistry_service.assess(chemistry_snapshot_factory(smiles))

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.INVALID
    assert result.code is code
    assert not hasattr(result, "canonical_isomeric_smiles")


@pytest.mark.parametrize("smiles", ("CC(F)Cl", "FC=CF"))
def test_unspecified_potential_stereo_is_ambiguous(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    smiles: str,
) -> None:
    result = chemistry_service.assess(chemistry_snapshot_factory(smiles))

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.AMBIGUOUS
    assert result.code is StructureFailureCode.STEREOCHEMISTRY_UNSPECIFIED


@pytest.mark.parametrize(
    "smiles",
    (
        "C[C@H](C)C",
        "C/C",
        "F/C=C(F)F",
        "[Pt@SP1](Cl)(Cl)(N)N",
    ),
)
def test_silent_stereo_loss_and_non_tetrahedral_stereo_are_rejected(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    smiles: str,
) -> None:
    result = chemistry_service.assess(chemistry_snapshot_factory(smiles))

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.UNSUPPORTED
    assert result.code is StructureFailureCode.STRUCTURE_FEATURE_UNSUPPORTED


@pytest.mark.parametrize(
    "smiles",
    ("C*", "[*:1]", "[*:0]", "[C:0]", "C~C", "C->N", "C<-N", "[CH3]"),
)
def test_query_map_dummy_disallowed_bond_and_radical_features_are_rejected(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    smiles: str,
) -> None:
    result = chemistry_service.assess(chemistry_snapshot_factory(smiles))

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.UNSUPPORTED
    assert result.code is StructureFailureCode.STRUCTURE_FEATURE_UNSUPPORTED


def test_multicomponent_input_is_ambiguous_without_fragment_normalization(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    result = chemistry_service.assess(chemistry_snapshot_factory("CCO.[Na+]"))

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.AMBIGUOUS
    assert result.code is StructureFailureCode.MULTICOMPONENT_STRUCTURE_AMBIGUOUS
    assert not hasattr(result, "canonical_isomeric_smiles")


def test_readiness_reassesses_source_before_accepting_valid_result(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    good_snapshot = chemistry_snapshot_factory("CCO")
    bad_snapshot = chemistry_snapshot_factory("C1CC")
    good = chemistry_service.assess(good_snapshot)
    assert isinstance(good, ValidStructureAssessment)
    bad_reference = bad_snapshot.representative_smiles_reference()
    assert bad_reference is not None
    forged = ValidStructureAssessment(
        **{
            **good.model_dump(mode="python"),
            "source_reference": bad_reference,
        }
    )

    readiness = validate_generation_readiness(
        bad_snapshot,
        forged,
        structure_assessment_resolver=chemistry_service.assess,
    )

    assert not readiness.can_generate
    assert "STRUCTURE_ASSESSMENT_MISMATCH" in {finding.code for finding in readiness.findings}
