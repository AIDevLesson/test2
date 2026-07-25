from __future__ import annotations

import logging
from collections.abc import Callable

import pytest
from patentpilot.adapters.chemistry import RdkitChemistryService
from patentpilot.adapters.chemistry import rdkit_service as adapter_module
from patentpilot.domain.inputs import InputSnapshot
from patentpilot.domain.structures import (
    NonValidStructureAssessment,
    StructureAssessmentOutcome,
    StructureFailureCode,
    ValidStructureAssessment,
)

SnapshotFactory = Callable[..., InputSnapshot]


def _bond_budget_smiles() -> str:
    atoms = ["C"] * 256
    pairs = [(index, index + 128) for index in range(128)] + [(0, 2), (1, 3)]
    for label, (begin, end) in enumerate(pairs, start=100):
        ring = f"%({label})"
        atoms[begin] += ring
        atoms[end] += ring
    smiles = "".join(atoms)
    assert len(smiles) <= 2_048
    return smiles


@pytest.mark.parametrize(
    "smiles",
    (
        "[C+255]",
        "[C+256]",
        "[65536CH4]",
        "[65537CH4]",
        "[CH256]",
        "[CH257]",
        "[NH4+9]",
        "C%(1000)CC%(1000)",
    ),
)
def test_bracket_numeric_and_extended_ring_overflow_is_pre_parser_rejected(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    smiles: str,
) -> None:
    result = chemistry_service.assess(chemistry_snapshot_factory(smiles))

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.UNSUPPORTED
    assert result.code is StructureFailureCode.STRUCTURE_FEATURE_UNSUPPORTED


def test_known_isotope_passes_and_unknown_bounded_isotope_fails_closed(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    known = chemistry_service.assess(chemistry_snapshot_factory("[13CH4]"))
    unknown = chemistry_service.assess(chemistry_snapshot_factory("[399CH4]"))

    assert isinstance(known, ValidStructureAssessment)
    assert isinstance(unknown, NonValidStructureAssessment)
    assert unknown.outcome is StructureAssessmentOutcome.UNSUPPORTED


@pytest.mark.parametrize(
    "smiles",
    (
        "CCO ethanol",
        "CCO\n",
        "\uff23\uff23\uff2f",
        "CCO|$C2;O1$|",
    ),
)
def test_non_ascii_whitespace_names_and_cxsmiles_are_not_accepted(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    smiles: str,
) -> None:
    result = chemistry_service.assess(chemistry_snapshot_factory(smiles))

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.INVALID
    assert result.code is StructureFailureCode.SMILES_PARSE_FAILED


@pytest.mark.parametrize(
    "smiles",
    (
        "C" * 2_049,
        "C" * 257,
        ".".join(("C",) * 9),
    ),
)
def test_length_atom_and_component_budget_n_plus_one_fail_before_chemistry(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    smiles: str,
) -> None:
    result = chemistry_service.assess(chemistry_snapshot_factory(smiles))

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.BUDGET_EXCEEDED
    assert result.code is StructureFailureCode.STRUCTURE_LIMIT_EXCEEDED


def test_unsanitized_bond_budget_n_plus_one_fails_closed(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    result = chemistry_service.assess(chemistry_snapshot_factory(_bond_budget_smiles()))

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.BUDGET_EXCEEDED
    assert result.code is StructureFailureCode.STRUCTURE_LIMIT_EXCEEDED


def test_eight_lexical_components_are_bounded_but_still_ambiguous(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    result = chemistry_service.assess(chemistry_snapshot_factory(".".join(("C",) * 8)))

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.AMBIGUOUS
    assert result.code is StructureFailureCode.MULTICOMPONENT_STRUCTURE_AMBIGUOUS


def test_rdkit_parser_diagnostics_and_raw_sentinel_do_not_escape(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    capfd: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    sentinel = "CONFIDENTIAL_SENTINEL_C1("
    caplog.set_level(logging.DEBUG)

    result = chemistry_service.assess(chemistry_snapshot_factory(sentinel))
    captured = capfd.readouterr()
    rendered_logs = " ".join(record.getMessage() for record in caplog.records)

    assert isinstance(result, NonValidStructureAssessment)
    assert sentinel not in repr(result)
    assert sentinel not in captured.out
    assert sentinel not in captured.err
    assert sentinel not in rendered_logs


def test_injected_rdkit_exception_does_not_expose_raw_sentinel(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    capfd: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sentinel = "SYNTHETIC-CONFIDENTIAL-RDKIT-EXCEPTION"
    caplog.set_level(logging.DEBUG)

    def fail_parse(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError(sentinel)

    monkeypatch.setattr(adapter_module.Chem, "MolFromSmiles", fail_parse)
    result = chemistry_service.assess(chemistry_snapshot_factory("CCO"))
    captured = capfd.readouterr()
    rendered_logs = " ".join(record.getMessage() for record in caplog.records)

    assert isinstance(result, NonValidStructureAssessment)
    assert result.outcome is StructureAssessmentOutcome.FAILED
    assert result.code is StructureFailureCode.CHEMISTRY_INTERNAL_FAILURE
    assert sentinel not in repr(result)
    assert sentinel not in captured.out
    assert sentinel not in captured.err
    assert sentinel not in rendered_logs
