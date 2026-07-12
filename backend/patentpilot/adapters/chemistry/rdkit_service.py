"""Bounded RDKit assessment and in-memory PNG depiction.

The adapter intentionally supports only one user-provided, fully specified molecular
graph.  It does not enumerate structures, normalize salts, infer tautomers, assess
synthesis, or make patent-scope conclusions.
"""

from __future__ import annotations

import hashlib
import importlib
import re
import threading
import zlib
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Final, Literal, cast

from patentpilot.domain.base import value_sha256
from patentpilot.domain.inputs import InputSnapshot
from patentpilot.domain.provenance import InputFieldReference
from patentpilot.domain.structures import (
    CANONICALIZATION_SCHEME,
    MAX_CANONICAL_SMILES_LENGTH,
    MAX_CHEMISTRY_INPUT_CHARS,
    MAX_PNG_BYTES,
    MAX_PNG_HEIGHT,
    MAX_PNG_WIDTH,
    MAX_STRUCTURE_ATOMS,
    MAX_STRUCTURE_BONDS,
    MAX_STRUCTURE_COMPONENTS,
    STRUCTURE_POLICY_VERSION,
    STRUCTURE_SOURCE_FIELD_PATH,
    DepictionFailure,
    DepictionFailureCode,
    DepictionResult,
    NonValidOutcome,
    NonValidStructureAssessment,
    RenderedPng,
    StructureAssessmentOutcome,
    StructureAssessmentResult,
    StructureFailureCode,
    ValidStructureAssessment,
    compute_canonical_sha256,
    compute_structure_key_sha256,
)
from PIL import Image
from pydantic import SecretBytes

Chem: Any = importlib.import_module("rdkit.Chem")
rdBase: Any = importlib.import_module("rdkit.rdBase")
rdDepictor: Any = importlib.import_module("rdkit.Chem.rdDepictor")
rdMolDraw2D: Any = importlib.import_module("rdkit.Chem.Draw.rdMolDraw2D")

_ALLOWED_BOND_TYPES: Final = frozenset({"SINGLE", "DOUBLE", "TRIPLE", "AROMATIC"})
_ALLOWED_CHIRAL_TAGS: Final = frozenset(
    {"CHI_UNSPECIFIED", "CHI_TETRAHEDRAL_CW", "CHI_TETRAHEDRAL_CCW"}
)
_ALLOWED_BOND_STEREO: Final = frozenset({"STEREONONE", "STEREOE", "STEREOZ"})
_ALLOWED_BOND_DIRECTIONS: Final = frozenset({"NONE", "ENDDOWNRIGHT", "ENDUPRIGHT"})
_ALLOWED_SPECIFIED_STEREO: Final = frozenset({"Atom_Tetrahedral", "Bond_Double"})
_DIRECTIONAL_BOND_VALUES: Final = frozenset({"ENDDOWNRIGHT", "ENDUPRIGHT"})
_PNG_CHUNK_ALLOWLIST: Final = frozenset({b"IHDR", b"bKGD", b"IDAT", b"IEND"})
_BRACKET_ATOM_PATTERN: Final = re.compile(r"\[([^\[\]]*)\]")
_ATOM_MAP_PATTERN: Final = re.compile(r":\d+")
_EXPLICIT_H_PATTERN: Final = re.compile(r"H(\d*)")
_EXTENDED_STEREO_PATTERN: Final = re.compile(r"@(?:TH|AL|SP|TB|OH)\d*")
_CHIRAL_MARKER_PATTERN: Final = re.compile(r"@@|@")
_RDKIT_LOCK: Final = threading.RLock()
_PERIODIC_TABLE: Final = Chem.GetPeriodicTable()
_MOL_SANITIZE_EXCEPTION: Final = Chem.rdchem.MolSanitizeException


class _ChemistryRejection(Exception):
    """A static, non-sensitive assessment rejection."""

    def __init__(
        self,
        outcome: StructureAssessmentOutcome,
        code: StructureFailureCode,
    ) -> None:
        self.outcome = outcome
        self.code = code
        super().__init__("The structure was rejected by the bounded chemistry policy.")


class _PngBudgetExceeded(Exception):
    def __init__(self) -> None:
        super().__init__("The depiction exceeded its fixed in-memory budget.")


class _PngValidationError(Exception):
    def __init__(self) -> None:
        super().__init__("The generated depiction failed its static PNG checks.")


@dataclass(frozen=True, slots=True)
class _LexicalFacts:
    component_count: int
    chiral_marker_count: int
    directional_marker_count: int


@dataclass(frozen=True, slots=True)
class _ParsedMolecule:
    molecule: Any
    atom_count: int
    bond_count: int
    component_count: int


@dataclass(frozen=True, slots=True)
class _ValidatedMolecule:
    molecule: Any
    canonical_smiles: str
    atom_count: int
    bond_count: int
    component_count: int


def _reject_invalid_parse() -> None:
    raise _ChemistryRejection(
        StructureAssessmentOutcome.INVALID,
        StructureFailureCode.SMILES_PARSE_FAILED,
    )


def _reject_unsupported() -> None:
    raise _ChemistryRejection(
        StructureAssessmentOutcome.UNSUPPORTED,
        StructureFailureCode.STRUCTURE_FEATURE_UNSUPPORTED,
    )


def _reject_limit() -> None:
    raise _ChemistryRejection(
        StructureAssessmentOutcome.BUDGET_EXCEEDED,
        StructureFailureCode.STRUCTURE_LIMIT_EXCEEDED,
    )


def _reject_unspecified_stereo() -> None:
    raise _ChemistryRejection(
        StructureAssessmentOutcome.AMBIGUOUS,
        StructureFailureCode.STEREOCHEMISTRY_UNSPECIFIED,
    )


def _parse_bounded_decimal(digits: str, *, maximum: int) -> int:
    if not digits or len(digits) > len(str(maximum)):
        _reject_unsupported()
    value = int(digits)
    if value > maximum:
        _reject_unsupported()
    return value


def _atom_symbol_end(content: str, start: int) -> int:
    if start >= len(content):
        return start
    first = content[start]
    if first == "*":
        return start + 1
    if first == "#":
        _reject_unsupported()
    if first.isupper():
        if start + 1 < len(content) and content[start + 1].islower():
            return start + 2
        return start + 1
    if first.islower():
        if content[start : start + 2] in {"se", "as"}:
            return start + 2
        return start + 1
    return start


def _validate_bracket_numbers(content: str) -> int:
    if _ATOM_MAP_PATTERN.search(content):
        _reject_unsupported()
    if _EXTENDED_STEREO_PATTERN.search(content):
        _reject_unsupported()

    isotope_end = 0
    while isotope_end < len(content) and content[isotope_end].isdigit():
        isotope_end += 1
    if isotope_end:
        isotope = _parse_bounded_decimal(content[:isotope_end], maximum=399)
        if isotope == 0:
            _reject_unsupported()

    symbol_end = _atom_symbol_end(content, isotope_end)
    remainder = content[symbol_end:]
    hydrogen_matches = tuple(_EXPLICIT_H_PATTERN.finditer(remainder))
    if remainder.count("H") != len(hydrogen_matches) or len(hydrogen_matches) > 1:
        _reject_unsupported()
    for match in hydrogen_matches:
        digits = match.group(1)
        hydrogen_count = 1 if not digits else _parse_bounded_decimal(digits, maximum=8)
        if hydrogen_count == 0:
            _reject_unsupported()

    index = 0
    while index < len(remainder):
        sign = remainder[index]
        if sign not in {"+", "-"}:
            index += 1
            continue
        index += 1
        digit_start = index
        while index < len(remainder) and remainder[index].isdigit():
            index += 1
        if index > digit_start:
            magnitude = _parse_bounded_decimal(remainder[digit_start:index], maximum=8)
            if magnitude == 0:
                _reject_unsupported()
            continue
        repeated = 1
        while index < len(remainder) and remainder[index] == sign:
            repeated += 1
            index += 1
        if repeated > 8:
            _reject_unsupported()

    markers = tuple(_CHIRAL_MARKER_PATTERN.finditer(content))
    if len(markers) > 1:
        _reject_unsupported()
    return len(markers)


def _validate_extended_ring_labels(smiles: str) -> None:
    search_from = 0
    while True:
        marker = smiles.find("%(", search_from)
        if marker < 0:
            return
        closing = smiles.find(")", marker + 2)
        if closing < 0:
            _reject_invalid_parse()
        digits = smiles[marker + 2 : closing]
        _parse_bounded_decimal(digits, maximum=999)
        search_from = closing + 1


def _lexical_preflight(smiles: str) -> _LexicalFacts:
    if not smiles or len(smiles) > MAX_CHEMISTRY_INPUT_CHARS:
        _reject_limit()
    if not smiles.isascii() or any(
        character.isspace() or not 0x21 <= ord(character) <= 0x7E for character in smiles
    ):
        _reject_invalid_parse()

    component_count = smiles.count(".") + 1
    if component_count > MAX_STRUCTURE_COMPONENTS:
        _reject_limit()
    _validate_extended_ring_labels(smiles)

    chiral_marker_count = 0
    for match in _BRACKET_ATOM_PATTERN.finditer(smiles):
        chiral_marker_count += _validate_bracket_numbers(match.group(1))
    return _LexicalFacts(
        component_count=component_count,
        chiral_marker_count=chiral_marker_count,
        directional_marker_count=smiles.count("/") + smiles.count("\\"),
    )


def _strict_parser_parameters() -> Any:
    parameters = Chem.SmilesParserParams()
    parameters.sanitize = False
    parameters.removeHs = False
    parameters.allowCXSMILES = False
    parameters.parseName = False
    parameters.strictCXSMILES = True
    return parameters


def _parse_without_sanitizing(smiles: str) -> Any:
    molecule = Chem.MolFromSmiles(smiles, _strict_parser_parameters())
    if molecule is None:
        _reject_invalid_parse()
    return molecule


def _component_count(molecule: Any) -> int:
    return len(Chem.GetMolFrags(molecule, asMols=False))


def _validate_isotopes_and_features(molecule: Any, *, include_radicals: bool) -> None:
    for atom in molecule.GetAtoms():
        atomic_number = atom.GetAtomicNum()
        isotope = atom.GetIsotope()
        if atomic_number <= 0 or atom.HasQuery() or atom.GetAtomMapNum() != 0:
            _reject_unsupported()
        if abs(int(atom.GetFormalCharge())) > 8:
            _reject_unsupported()
        if isotope and (
            isotope > 399 or _PERIODIC_TABLE.GetMassForIsotope(atomic_number, isotope) <= 0.0
        ):
            _reject_unsupported()
        if include_radicals and atom.GetNumRadicalElectrons() != 0:
            _reject_unsupported()

    for bond in molecule.GetBonds():
        if bond.HasQuery() or str(bond.GetBondType()) not in _ALLOWED_BOND_TYPES:
            _reject_unsupported()


def _sanitize(molecule: Any) -> None:
    try:
        Chem.SanitizeMol(molecule)
    except _MOL_SANITIZE_EXCEPTION as error:
        raise _ChemistryRejection(
            StructureAssessmentOutcome.INVALID,
            StructureFailureCode.SMILES_SANITIZATION_FAILED,
        ) from error


def _bond_is_adjacent_to(molecule: Any, bond: Any, centered_bond_index: int) -> bool:
    centered = molecule.GetBondWithIdx(centered_bond_index)
    return bool(
        {
            bond.GetBeginAtomIdx(),
            bond.GetEndAtomIdx(),
        }
        & {
            centered.GetBeginAtomIdx(),
            centered.GetEndAtomIdx(),
        }
    )


def _validate_stereochemistry(molecule: Any, lexical: _LexicalFacts) -> None:
    Chem.AssignStereochemistry(molecule, cleanIt=True, force=True)
    potential_stereo = tuple(Chem.FindPotentialStereo(molecule, cleanIt=False, flagPossible=True))

    specified_atom_centers: set[int] = set()
    specified_double_bonds: set[int] = set()
    for stereo in potential_stereo:
        specified = str(stereo.specified)
        stereo_type = str(stereo.type)
        if stereo_type not in _ALLOWED_SPECIFIED_STEREO:
            _reject_unsupported()
        if specified == "Unspecified":
            _reject_unspecified_stereo()
        if specified != "Specified":
            _reject_unsupported()
        if stereo_type == "Atom_Tetrahedral":
            specified_atom_centers.add(int(stereo.centeredOn))
        else:
            specified_double_bonds.add(int(stereo.centeredOn))

    for atom in molecule.GetAtoms():
        if str(atom.GetChiralTag()) not in _ALLOWED_CHIRAL_TAGS:
            _reject_unsupported()
    if lexical.chiral_marker_count != len(specified_atom_centers):
        _reject_unsupported()

    directional_bonds = tuple(
        bond for bond in molecule.GetBonds() if str(bond.GetBondDir()) in _DIRECTIONAL_BOND_VALUES
    )
    for bond in molecule.GetBonds():
        if str(bond.GetStereo()) not in _ALLOWED_BOND_STEREO:
            _reject_unsupported()
        if str(bond.GetBondDir()) not in _ALLOWED_BOND_DIRECTIONS:
            _reject_unsupported()
    if lexical.directional_marker_count != len(directional_bonds):
        _reject_unsupported()
    if bool(directional_bonds) != bool(specified_double_bonds):
        _reject_unsupported()
    if any(
        not any(
            _bond_is_adjacent_to(molecule, directional, stereo_bond)
            for stereo_bond in specified_double_bonds
        )
        for directional in directional_bonds
    ):
        _reject_unsupported()
    if any(
        not any(
            _bond_is_adjacent_to(molecule, directional, stereo_bond)
            for directional in directional_bonds
        )
        for stereo_bond in specified_double_bonds
    ):
        _reject_unsupported()


def _parse_and_validate_once(smiles: str) -> _ParsedMolecule:
    lexical = _lexical_preflight(smiles)
    molecule = _parse_without_sanitizing(smiles)
    atom_count = int(molecule.GetNumAtoms())
    bond_count = int(molecule.GetNumBonds())
    parsed_component_count = _component_count(molecule)
    if (
        atom_count < 1
        or atom_count > MAX_STRUCTURE_ATOMS
        or bond_count > MAX_STRUCTURE_BONDS
        or parsed_component_count > MAX_STRUCTURE_COMPONENTS
    ):
        _reject_limit()
    if parsed_component_count != lexical.component_count:
        _reject_invalid_parse()
    if parsed_component_count != 1:
        raise _ChemistryRejection(
            StructureAssessmentOutcome.AMBIGUOUS,
            StructureFailureCode.MULTICOMPONENT_STRUCTURE_AMBIGUOUS,
        )

    _validate_isotopes_and_features(molecule, include_radicals=False)
    _sanitize(molecule)
    _validate_isotopes_and_features(molecule, include_radicals=True)
    _validate_stereochemistry(molecule, lexical)
    return _ParsedMolecule(
        molecule=molecule,
        atom_count=atom_count,
        bond_count=bond_count,
        component_count=parsed_component_count,
    )


def _canonicalize(molecule: Any) -> str:
    canonical = cast(
        str,
        Chem.MolToSmiles(
            molecule,
            canonical=True,
            isomericSmiles=True,
        ),
    )
    if (
        not canonical
        or len(canonical) > MAX_CANONICAL_SMILES_LENGTH
        or not canonical.isascii()
        or any(character.isspace() for character in canonical)
    ):
        _reject_limit()
    return canonical


def _validate_with_round_trip(smiles: str) -> _ValidatedMolecule:
    first = _parse_and_validate_once(smiles)
    canonical = _canonicalize(first.molecule)
    canonical_result = _parse_and_validate_once(canonical)
    if _canonicalize(canonical_result.molecule) != canonical:
        raise RuntimeError("Canonical chemistry identity is not idempotent.")
    return _ValidatedMolecule(
        molecule=canonical_result.molecule,
        canonical_smiles=canonical,
        atom_count=canonical_result.atom_count,
        bond_count=canonical_result.bond_count,
        component_count=canonical_result.component_count,
    )


def _expected_source_reference(snapshot: InputSnapshot, smiles: str) -> InputFieldReference:
    return InputFieldReference(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        field_path=STRUCTURE_SOURCE_FIELD_PATH,
        value_sha256=value_sha256(smiles),
    )


def _source_is_exact(
    snapshot: InputSnapshot,
    expected: InputFieldReference,
) -> bool:
    references = snapshot.inputs.representative_smiles.provenance.source_references
    return references == (expected,) and snapshot.reference_is_current(expected)


def _non_valid(
    snapshot: InputSnapshot,
    reference: InputFieldReference,
    outcome: StructureAssessmentOutcome,
    code: StructureFailureCode,
) -> NonValidStructureAssessment:
    return NonValidStructureAssessment(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        source_reference=reference,
        outcome=cast(NonValidOutcome, outcome),
        code=code,
    )


def _safe_sha256(value: object) -> str:
    if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value):
        return value
    return "0" * 64


def _depiction_source_reference(
    snapshot: InputSnapshot,
    structure: ValidStructureAssessment,
) -> InputFieldReference:
    smiles = snapshot.inputs.representative_smiles.value
    if isinstance(smiles, str):
        digest = value_sha256(smiles)
    else:
        candidate = getattr(structure, "source_reference", None)
        digest = _safe_sha256(getattr(candidate, "value_sha256", None))
    return InputFieldReference(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        field_path=STRUCTURE_SOURCE_FIELD_PATH,
        value_sha256=digest,
    )


def _depiction_failure(
    snapshot: InputSnapshot,
    structure: ValidStructureAssessment,
    code: DepictionFailureCode,
) -> DepictionFailure:
    return DepictionFailure(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        source_reference=_depiction_source_reference(snapshot, structure),
        structure_key_sha256=_safe_sha256(getattr(structure, "structure_key_sha256", None)),
        canonical_sha256=_safe_sha256(getattr(structure, "canonical_sha256", None)),
        code=code,
    )


def _validate_png_chunks(content: bytes) -> None:
    if len(content) > MAX_PNG_BYTES:
        raise _PngBudgetExceeded()
    if len(content) < 33 or not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise _PngValidationError()

    offset = 8
    chunk_types: list[bytes] = []
    seen_background = False
    seen_image_data = False
    ended = False
    while offset < len(content):
        if len(content) - offset < 12:
            raise _PngValidationError()
        length = int.from_bytes(content[offset : offset + 4], "big")
        chunk_type = content[offset + 4 : offset + 8]
        data_start = offset + 8
        data_end = data_start + length
        chunk_end = data_end + 4
        if chunk_end > len(content) or chunk_type not in _PNG_CHUNK_ALLOWLIST:
            raise _PngValidationError()
        expected_crc = int.from_bytes(content[data_end:chunk_end], "big")
        actual_crc = zlib.crc32(chunk_type + content[data_start:data_end]) & 0xFFFFFFFF
        if expected_crc != actual_crc:
            raise _PngValidationError()

        if not chunk_types and chunk_type != b"IHDR":
            raise _PngValidationError()
        if chunk_type == b"IHDR":
            if chunk_types or length != 13:
                raise _PngValidationError()
            header = content[data_start:data_end]
            if (
                int.from_bytes(header[0:4], "big") != MAX_PNG_WIDTH
                or int.from_bytes(header[4:8], "big") != MAX_PNG_HEIGHT
                or header[8:] != bytes((8, 2, 0, 0, 0))
            ):
                raise _PngValidationError()
        elif chunk_type == b"bKGD":
            if seen_background or seen_image_data or length != 6:
                raise _PngValidationError()
            seen_background = True
        elif chunk_type == b"IDAT":
            if ended:
                raise _PngValidationError()
            seen_image_data = True
        else:
            if length != 0 or not seen_image_data:
                raise _PngValidationError()
            ended = True

        chunk_types.append(chunk_type)
        offset = chunk_end
        if ended:
            break

    if not ended or offset != len(content) or chunk_types.count(b"IHDR") != 1:
        raise _PngValidationError()
    if chunk_types.count(b"IEND") != 1 or not seen_image_data:
        raise _PngValidationError()
    first_image_data = chunk_types.index(b"IDAT")
    last_image_data = len(chunk_types) - 1 - chunk_types[::-1].index(b"IDAT")
    if any(chunk != b"IDAT" for chunk in chunk_types[first_image_data : last_image_data + 1]):
        raise _PngValidationError()


def _validate_png_decode(content: bytes) -> None:
    try:
        with Image.open(BytesIO(content), formats=("PNG",)) as image:
            if (
                image.format != "PNG"
                or image.size != (MAX_PNG_WIDTH, MAX_PNG_HEIGHT)
                or image.mode != "RGB"
                or getattr(image, "n_frames", 1) != 1
                or bool(getattr(image, "is_animated", False))
                or image.info
            ):
                raise _PngValidationError()
            image.verify()
        with Image.open(BytesIO(content), formats=("PNG",)) as image:
            image.load()
            if (
                image.size != (MAX_PNG_WIDTH, MAX_PNG_HEIGHT)
                or image.mode != "RGB"
                or image.getbbox() is None
            ):
                raise _PngValidationError()
            extrema = cast(
                tuple[tuple[int, int], tuple[int, int], tuple[int, int]],
                image.getextrema(),
            )
            if not any(minimum != maximum for minimum, maximum in extrema):
                raise _PngValidationError()
    except (_PngBudgetExceeded, _PngValidationError):
        raise
    except Exception as error:
        raise _PngValidationError() from error


def _render_png(molecule: Any) -> bytes:
    drawing_molecule = Chem.Mol(molecule)
    rdDepictor.Compute2DCoords(
        drawing_molecule,
        canonOrient=True,
        clearConfs=True,
        forceRDKit=True,
    )
    prepared = rdMolDraw2D.PrepareMolForDrawing(
        drawing_molecule,
        kekulize=True,
        addChiralHs=True,
        wedgeBonds=True,
        forceCoords=False,
    )
    drawer = rdMolDraw2D.MolDraw2DCairo(MAX_PNG_WIDTH, MAX_PNG_HEIGHT)
    options = drawer.drawOptions()
    options.includeMetadata = False
    options.clearBackground = True
    drawer.DrawMolecule(prepared)
    drawer.FinishDrawing()
    content = bytes(drawer.GetDrawingText())
    _validate_png_chunks(content)
    _validate_png_decode(content)
    return content


class RdkitChemistryService:
    """Fail-closed local implementation of the chemistry application port."""

    tool_version: str = rdBase.rdkitVersion

    def assess(self, snapshot: InputSnapshot) -> StructureAssessmentResult | None:
        smiles = snapshot.inputs.representative_smiles.value
        if smiles is None:
            return None
        reference = _expected_source_reference(snapshot, smiles)
        if not _source_is_exact(snapshot, reference):
            return _non_valid(
                snapshot,
                reference,
                StructureAssessmentOutcome.FAILED,
                StructureFailureCode.SOURCE_BINDING_MISMATCH,
            )

        try:
            with _RDKIT_LOCK, rdBase.BlockLogs():
                validated = _validate_with_round_trip(smiles)
            canonical_hash = compute_canonical_sha256(validated.canonical_smiles)
            structure_key = compute_structure_key_sha256(
                canonicalization_scheme=CANONICALIZATION_SCHEME,
                policy_version=STRUCTURE_POLICY_VERSION,
                tool_version=self.tool_version,
                canonical_isomeric_smiles=validated.canonical_smiles,
            )
            return ValidStructureAssessment(
                case_id=snapshot.case_id,
                snapshot_id=snapshot.snapshot_id,
                source_reference=reference,
                tool_version=self.tool_version,
                canonical_isomeric_smiles=validated.canonical_smiles,
                canonical_sha256=canonical_hash,
                structure_key_sha256=structure_key,
                atom_count=validated.atom_count,
                bond_count=validated.bond_count,
                component_count=cast(Literal[1], validated.component_count),
            )
        except _ChemistryRejection as rejection:
            return _non_valid(
                snapshot,
                reference,
                rejection.outcome,
                rejection.code,
            )
        except Exception:
            return _non_valid(
                snapshot,
                reference,
                StructureAssessmentOutcome.FAILED,
                StructureFailureCode.CHEMISTRY_INTERNAL_FAILURE,
            )

    def depict_png(
        self,
        snapshot: InputSnapshot,
        structure: ValidStructureAssessment,
    ) -> DepictionResult:
        try:
            current_reference = snapshot.representative_smiles_reference()
        except ValueError:
            current_reference = None
        try:
            structure = ValidStructureAssessment.model_validate(structure)
        except Exception:
            return _depiction_failure(
                snapshot,
                structure,
                DepictionFailureCode.DEPICTION_IDENTITY_MISMATCH,
            )
        reassessed = self.assess(snapshot)
        if (
            current_reference is None
            or not isinstance(reassessed, ValidStructureAssessment)
            or reassessed != structure
            or structure.case_id != snapshot.case_id
            or structure.snapshot_id != snapshot.snapshot_id
            or structure.source_reference != current_reference
            or not snapshot.reference_is_current(current_reference)
        ):
            return _depiction_failure(
                snapshot,
                structure,
                DepictionFailureCode.DEPICTION_IDENTITY_MISMATCH,
            )
        try:
            with _RDKIT_LOCK, rdBase.BlockLogs():
                validated = _validate_with_round_trip(structure.canonical_isomeric_smiles)
                expected_canonical_hash = compute_canonical_sha256(validated.canonical_smiles)
                expected_key = compute_structure_key_sha256(
                    canonicalization_scheme=CANONICALIZATION_SCHEME,
                    policy_version=STRUCTURE_POLICY_VERSION,
                    tool_version=self.tool_version,
                    canonical_isomeric_smiles=validated.canonical_smiles,
                )
                if (
                    structure.canonicalization_scheme != CANONICALIZATION_SCHEME
                    or structure.policy_version != STRUCTURE_POLICY_VERSION
                    or structure.tool_version != self.tool_version
                    or structure.canonical_isomeric_smiles != validated.canonical_smiles
                    or structure.canonical_sha256 != expected_canonical_hash
                    or structure.structure_key_sha256 != expected_key
                    or structure.atom_count != validated.atom_count
                    or structure.bond_count != validated.bond_count
                    or structure.component_count != validated.component_count
                ):
                    return _depiction_failure(
                        snapshot,
                        structure,
                        DepictionFailureCode.DEPICTION_IDENTITY_MISMATCH,
                    )
                content = _render_png(validated.molecule)
            return RenderedPng(
                case_id=structure.case_id,
                snapshot_id=structure.snapshot_id,
                source_reference=structure.source_reference,
                structure_key_sha256=structure.structure_key_sha256,
                canonical_sha256=structure.canonical_sha256,
                png_bytes=SecretBytes(content),
                png_sha256=hashlib.sha256(content).hexdigest(),
                width=600,
                height=400,
            )
        except _PngBudgetExceeded:
            return _depiction_failure(
                snapshot,
                structure,
                DepictionFailureCode.DEPICTION_BUDGET_EXCEEDED,
            )
        except _ChemistryRejection:
            return _depiction_failure(
                snapshot,
                structure,
                DepictionFailureCode.DEPICTION_IDENTITY_MISMATCH,
            )
        except Exception:
            return _depiction_failure(
                snapshot,
                structure,
                DepictionFailureCode.DEPICTION_FAILED,
            )
