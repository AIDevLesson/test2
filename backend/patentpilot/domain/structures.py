"""Persistence-independent chemistry assessment and depiction contracts."""

from __future__ import annotations

import hashlib
import zlib
from collections.abc import Callable, Sequence
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, Field, SecretBytes, field_validator, model_validator

from patentpilot.domain.base import (
    MAX_SMILES_LENGTH,
    SHA256_PATTERN,
    DomainModel,
    require_non_blank,
)
from patentpilot.domain.provenance import InputFieldReference

CANONICALIZATION_SCHEME = "rdkit-canonical-isomeric-smiles-v1"
STRUCTURE_POLICY_VERSION = "patentpilot-structure-policy-v1"
STRUCTURE_KEY_NAMESPACE = b"patentpilot-structure-key-v1\x00"
STRUCTURE_SOURCE_FIELD_PATH = "/representative_smiles"

MAX_CHEMISTRY_INPUT_CHARS = 2_048
MAX_STRUCTURE_ATOMS = 256
MAX_STRUCTURE_BONDS = 384
MAX_STRUCTURE_COMPONENTS = 8
MAX_CANONICAL_SMILES_LENGTH = min(4_096, MAX_SMILES_LENGTH)
MAX_DUPLICATE_ASSESSMENTS = 100
MAX_PNG_WIDTH = 600
MAX_PNG_HEIGHT = 400
MAX_PNG_BYTES = 1_048_576
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_CHUNK_ALLOWLIST = frozenset({b"IHDR", b"bKGD", b"IDAT", b"IEND"})


def _validate_png_chunk_structure(content: bytes) -> None:
    offset = len(PNG_SIGNATURE)
    chunk_types: list[bytes] = []
    seen_background = False
    seen_image_data = False
    ended = False
    image_data_parts: list[bytes] = []
    while offset < len(content):
        if len(content) - offset < 12:
            raise ValueError("Rendered PNG has an incomplete chunk.")
        length = int.from_bytes(content[offset : offset + 4], "big")
        chunk_type = content[offset + 4 : offset + 8]
        data_start = offset + 8
        data_end = data_start + length
        chunk_end = data_end + 4
        if chunk_end > len(content) or chunk_type not in PNG_CHUNK_ALLOWLIST:
            raise ValueError("Rendered PNG contains a disallowed chunk.")
        expected_crc = int.from_bytes(content[data_end:chunk_end], "big")
        actual_crc = zlib.crc32(chunk_type + content[data_start:data_end]) & 0xFFFFFFFF
        if expected_crc != actual_crc:
            raise ValueError("Rendered PNG chunk integrity failed.")

        if not chunk_types and chunk_type != b"IHDR":
            raise ValueError("Rendered PNG must begin with IHDR.")
        if chunk_type == b"IHDR":
            if chunk_types or length != 13:
                raise ValueError("Rendered PNG has an invalid IHDR chunk.")
        elif chunk_type == b"bKGD":
            if seen_background or seen_image_data or length != 6:
                raise ValueError("Rendered PNG has an invalid background chunk.")
            seen_background = True
        elif chunk_type == b"IDAT":
            if ended:
                raise ValueError("Rendered PNG has image data after IEND.")
            seen_image_data = True
            image_data_parts.append(content[data_start:data_end])
        else:
            if length != 0 or not seen_image_data:
                raise ValueError("Rendered PNG has an invalid IEND chunk.")
            ended = True

        chunk_types.append(chunk_type)
        offset = chunk_end
        if ended:
            break

    if (
        not ended
        or offset != len(content)
        or chunk_types.count(b"IHDR") != 1
        or chunk_types.count(b"IEND") != 1
        or not seen_image_data
    ):
        raise ValueError("Rendered PNG chunk sequence is incomplete.")
    first_image_data = chunk_types.index(b"IDAT")
    last_image_data = len(chunk_types) - 1 - chunk_types[::-1].index(b"IDAT")
    if any(chunk != b"IDAT" for chunk in chunk_types[first_image_data : last_image_data + 1]):
        raise ValueError("Rendered PNG image data chunks must be contiguous.")

    expected_row_bytes = 1 + (MAX_PNG_WIDTH * 3)
    expected_decoded_bytes = MAX_PNG_HEIGHT * expected_row_bytes
    try:
        decompressor = zlib.decompressobj()
        decoded = decompressor.decompress(
            b"".join(image_data_parts),
            expected_decoded_bytes + 1,
        )
    except zlib.error as error:
        raise ValueError("Rendered PNG image data is not decodable.") from error
    if (
        len(decoded) != expected_decoded_bytes
        or not decompressor.eof
        or decompressor.unconsumed_tail
        or decompressor.unused_data
        or any(decoded[offset] > 4 for offset in range(0, len(decoded), expected_row_bytes))
    ):
        raise ValueError("Rendered PNG decoded data is inconsistent with its header.")


def _require_identity_token(value: str) -> str:
    require_non_blank(value)
    if (
        len(value) > 100
        or not value.isascii()
        or any(character.isspace() or not 0x21 <= ord(character) <= 0x7E for character in value)
    ):
        raise ValueError("Structure identity versions must use bounded ASCII tokens.")
    return value


def _require_canonical_smiles(value: str) -> str:
    require_non_blank(value)
    if (
        len(value) > MAX_CANONICAL_SMILES_LENGTH
        or not value.isascii()
        or any(character.isspace() for character in value)
    ):
        raise ValueError("Canonical SMILES must use non-whitespace ASCII characters.")
    return value


IdentityToken = Annotated[
    str,
    Field(min_length=1, max_length=100),
    AfterValidator(_require_identity_token),
]
CanonicalSmiles = Annotated[
    str,
    Field(min_length=1, max_length=MAX_CANONICAL_SMILES_LENGTH),
    AfterValidator(_require_canonical_smiles),
]
StrictAtomCount = Annotated[int, Field(strict=True, ge=1, le=MAX_STRUCTURE_ATOMS)]
StrictBondCount = Annotated[int, Field(strict=True, ge=0, le=MAX_STRUCTURE_BONDS)]


class StructureAssessmentOutcome(StrEnum):
    VALID = "valid"
    INVALID = "invalid"
    AMBIGUOUS = "ambiguous"
    UNSUPPORTED = "unsupported"
    BUDGET_EXCEEDED = "budget_exceeded"
    FAILED = "failed"


class StructureFailureCode(StrEnum):
    SOURCE_BINDING_MISMATCH = "SOURCE_BINDING_MISMATCH"
    SMILES_PARSE_FAILED = "SMILES_PARSE_FAILED"
    SMILES_SANITIZATION_FAILED = "SMILES_SANITIZATION_FAILED"
    STEREOCHEMISTRY_UNSPECIFIED = "STEREOCHEMISTRY_UNSPECIFIED"
    MULTICOMPONENT_STRUCTURE_AMBIGUOUS = "MULTICOMPONENT_STRUCTURE_AMBIGUOUS"
    STRUCTURE_FEATURE_UNSUPPORTED = "STRUCTURE_FEATURE_UNSUPPORTED"
    STRUCTURE_LIMIT_EXCEEDED = "STRUCTURE_LIMIT_EXCEEDED"
    CHEMISTRY_BUDGET_EXCEEDED = "CHEMISTRY_BUDGET_EXCEEDED"
    CHEMISTRY_INTERNAL_FAILURE = "CHEMISTRY_INTERNAL_FAILURE"


class DepictionFailureCode(StrEnum):
    DEPICTION_FAILED = "DEPICTION_FAILED"
    DEPICTION_BUDGET_EXCEEDED = "DEPICTION_BUDGET_EXCEEDED"
    DEPICTION_IDENTITY_MISMATCH = "DEPICTION_IDENTITY_MISMATCH"


_FAILURE_CODES_BY_OUTCOME = {
    StructureAssessmentOutcome.INVALID: frozenset(
        {
            StructureFailureCode.SMILES_PARSE_FAILED,
            StructureFailureCode.SMILES_SANITIZATION_FAILED,
        }
    ),
    StructureAssessmentOutcome.AMBIGUOUS: frozenset(
        {
            StructureFailureCode.STEREOCHEMISTRY_UNSPECIFIED,
            StructureFailureCode.MULTICOMPONENT_STRUCTURE_AMBIGUOUS,
        }
    ),
    StructureAssessmentOutcome.UNSUPPORTED: frozenset(
        {StructureFailureCode.STRUCTURE_FEATURE_UNSUPPORTED}
    ),
    StructureAssessmentOutcome.BUDGET_EXCEEDED: frozenset(
        {
            StructureFailureCode.STRUCTURE_LIMIT_EXCEEDED,
            StructureFailureCode.CHEMISTRY_BUDGET_EXCEEDED,
        }
    ),
    StructureAssessmentOutcome.FAILED: frozenset(
        {
            StructureFailureCode.SOURCE_BINDING_MISMATCH,
            StructureFailureCode.CHEMISTRY_INTERNAL_FAILURE,
        }
    ),
}


def compute_canonical_sha256(canonical_isomeric_smiles: str) -> str:
    """Hash exact canonical UTF-8 bytes; this is not a legal-equivalence identifier."""

    _require_canonical_smiles(canonical_isomeric_smiles)
    return hashlib.sha256(canonical_isomeric_smiles.encode("utf-8")).hexdigest()


def compute_structure_key_sha256(
    *,
    canonicalization_scheme: str,
    policy_version: str,
    tool_version: str,
    canonical_isomeric_smiles: str,
) -> str:
    """Return the exact version-scoped identity key used for canonical duplicates."""

    for value in (canonicalization_scheme, policy_version, tool_version):
        _require_identity_token(value)
    _require_canonical_smiles(canonical_isomeric_smiles)
    material = b"".join(
        (
            STRUCTURE_KEY_NAMESPACE,
            canonicalization_scheme.encode("utf-8"),
            b"\x00",
            policy_version.encode("utf-8"),
            b"\x00",
            tool_version.encode("utf-8"),
            b"\x00",
            canonical_isomeric_smiles.encode("utf-8"),
        )
    )
    return hashlib.sha256(material).hexdigest()


def _validate_source_binding(
    *,
    case_id: UUID,
    snapshot_id: UUID,
    source_reference: InputFieldReference,
) -> None:
    if (
        source_reference.case_id != case_id
        or source_reference.snapshot_id != snapshot_id
        or source_reference.field_path != STRUCTURE_SOURCE_FIELD_PATH
    ):
        raise ValueError("Structure assessment source binding is inconsistent.")


class StructureSourceBoundModel(DomainModel):
    """Common exact immutable snapshot binding for every chemistry result."""

    case_id: UUID
    snapshot_id: UUID
    source_reference: InputFieldReference

    @model_validator(mode="after")
    def validate_source_binding(self) -> StructureSourceBoundModel:
        _validate_source_binding(
            case_id=self.case_id,
            snapshot_id=self.snapshot_id,
            source_reference=self.source_reference,
        )
        return self


class ValidStructureAssessment(StructureSourceBoundModel):
    """RDKit-parsed result; it does not assert synthesis, performance, or claim scope."""

    outcome: Literal[StructureAssessmentOutcome.VALID] = StructureAssessmentOutcome.VALID
    canonicalization_scheme: Literal["rdkit-canonical-isomeric-smiles-v1"] = (
        "rdkit-canonical-isomeric-smiles-v1"
    )
    policy_version: Literal["patentpilot-structure-policy-v1"] = "patentpilot-structure-policy-v1"
    tool_version: IdentityToken
    canonical_isomeric_smiles: CanonicalSmiles = Field(repr=False)
    canonical_sha256: str = Field(pattern=SHA256_PATTERN)
    structure_key_sha256: str = Field(pattern=SHA256_PATTERN)
    atom_count: StrictAtomCount
    bond_count: StrictBondCount
    component_count: Literal[1] = 1

    @model_validator(mode="after")
    def validate_identity_hashes(self) -> ValidStructureAssessment:
        expected_canonical_hash = compute_canonical_sha256(self.canonical_isomeric_smiles)
        expected_structure_key = compute_structure_key_sha256(
            canonicalization_scheme=self.canonicalization_scheme,
            policy_version=self.policy_version,
            tool_version=self.tool_version,
            canonical_isomeric_smiles=self.canonical_isomeric_smiles,
        )
        if (
            self.canonical_sha256 != expected_canonical_hash
            or self.structure_key_sha256 != expected_structure_key
        ):
            raise ValueError("Canonical structure identity failed integrity validation.")
        return self


NonValidOutcome = Literal[
    StructureAssessmentOutcome.INVALID,
    StructureAssessmentOutcome.AMBIGUOUS,
    StructureAssessmentOutcome.UNSUPPORTED,
    StructureAssessmentOutcome.BUDGET_EXCEEDED,
    StructureAssessmentOutcome.FAILED,
]


class NonValidStructureAssessment(StructureSourceBoundModel):
    """Static, non-sensitive failure result with no canonical or depiction payload."""

    outcome: NonValidOutcome
    code: StructureFailureCode

    @model_validator(mode="after")
    def validate_failure_code(self) -> NonValidStructureAssessment:
        if self.code not in _FAILURE_CODES_BY_OUTCOME[self.outcome]:
            raise ValueError("Structure failure code does not match its outcome.")
        return self


StructureAssessmentResult = Annotated[
    ValidStructureAssessment | NonValidStructureAssessment,
    Field(discriminator="outcome"),
]


class RenderedPng(StructureSourceBoundModel):
    """Bounded in-memory PNG derived from one validated canonical structure."""

    outcome: Literal["rendered"] = "rendered"
    structure_key_sha256: str = Field(pattern=SHA256_PATTERN)
    canonical_sha256: str = Field(pattern=SHA256_PATTERN)
    png_bytes: SecretBytes = Field(repr=False)
    png_sha256: str = Field(pattern=SHA256_PATTERN)
    width: Literal[600] = 600
    height: Literal[400] = 400
    media_type: Literal["image/png"] = "image/png"
    color_mode: Literal["RGB"] = "RGB"
    frame_count: Literal[1] = 1

    @field_validator("png_bytes", mode="before")
    @classmethod
    def require_secret_bytes(cls, value: object) -> object:
        if not isinstance(value, (bytes, SecretBytes)):
            raise ValueError("Rendered PNG content must be bytes.")
        return value

    @model_validator(mode="after")
    def validate_png_contract(self) -> RenderedPng:
        content = self.png_bytes.get_secret_value()
        if not (29 <= len(content) <= MAX_PNG_BYTES) or not content.startswith(PNG_SIGNATURE):
            raise ValueError("Rendered PNG failed its bounded signature check.")
        _validate_png_chunk_structure(content)
        ihdr_length = int.from_bytes(content[8:12], "big")
        if ihdr_length != 13 or content[12:16] != b"IHDR":
            raise ValueError("Rendered PNG is missing its canonical header.")
        encoded_width = int.from_bytes(content[16:20], "big")
        encoded_height = int.from_bytes(content[20:24], "big")
        if encoded_width != self.width or encoded_height != self.height:
            raise ValueError("Rendered PNG dimensions do not match its header.")
        if content[24:29] != bytes((8, 2, 0, 0, 0)):
            raise ValueError("Rendered PNG must be a non-interlaced 8-bit RGB image.")
        if hashlib.sha256(content).hexdigest() != self.png_sha256:
            raise ValueError("Rendered PNG digest failed integrity validation.")
        return self


class DepictionFailure(StructureSourceBoundModel):
    """Static depiction failure without partial image data or paths."""

    outcome: Literal["failed"] = "failed"
    structure_key_sha256: str = Field(pattern=SHA256_PATTERN)
    canonical_sha256: str = Field(pattern=SHA256_PATTERN)
    code: DepictionFailureCode


DepictionResult = Annotated[
    RenderedPng | DepictionFailure,
    Field(discriminator="outcome"),
]


class CanonicalDuplicateGroup(DomainModel):
    """Exact duplicates under one fixed canonicalization namespace."""

    case_id: UUID
    canonicalization_scheme: Literal["rdkit-canonical-isomeric-smiles-v1"] = (
        "rdkit-canonical-isomeric-smiles-v1"
    )
    policy_version: Literal["patentpilot-structure-policy-v1"] = "patentpilot-structure-policy-v1"
    tool_version: IdentityToken
    canonical_sha256: str = Field(pattern=SHA256_PATTERN)
    structure_key_sha256: str = Field(pattern=SHA256_PATTERN)
    source_references: tuple[InputFieldReference, ...] = Field(
        min_length=2,
        max_length=MAX_DUPLICATE_ASSESSMENTS,
    )

    @model_validator(mode="after")
    def validate_duplicate_sources(self) -> CanonicalDuplicateGroup:
        if len(self.source_references) != len(set(self.source_references)):
            raise ValueError("Duplicate group source references must be unique.")
        for reference in self.source_references:
            _validate_source_binding(
                case_id=self.case_id,
                snapshot_id=reference.snapshot_id,
                source_reference=reference,
            )
        return self


class StructureIdentityError(ValueError):
    """Static base error for trusted duplicate-contract violations."""

    code = "STRUCTURE_IDENTITY_ERROR"


class StructureIdentityScopeError(StructureIdentityError):
    code = "STRUCTURE_IDENTITY_SCOPE_MISMATCH"

    def __init__(self) -> None:
        super().__init__("Structure assessments do not share one bounded identity scope.")


class StructureIdentityConflictError(StructureIdentityError):
    code = "STRUCTURE_IDENTITY_CONFLICT"

    def __init__(self) -> None:
        super().__init__("Structure assessment identity failed an integrity check.")


class StructureSourceBindingError(StructureIdentityError):
    code = "STRUCTURE_SOURCE_BINDING_MISMATCH"

    def __init__(self) -> None:
        super().__init__("Structure assessment source binding is not current.")


def _source_sort_key(reference: InputFieldReference) -> tuple[str, str, str, str]:
    return (
        str(reference.case_id),
        str(reference.snapshot_id),
        reference.field_path,
        reference.value_sha256,
    )


def detect_canonical_duplicates(
    assessments: Sequence[ValidStructureAssessment],
    *,
    assessment_resolver: Callable[[ValidStructureAssessment], bool],
) -> tuple[CanonicalDuplicateGroup, ...]:
    """Group exact duplicates after a trusted raw-snapshot reassessment resolver approves each."""

    if len(assessments) > MAX_DUPLICATE_ASSESSMENTS:
        raise StructureIdentityScopeError()
    if not assessments:
        return ()

    validated_assessments: list[ValidStructureAssessment] = []
    for assessment in assessments:
        try:
            validated = ValidStructureAssessment.model_validate(assessment)
            is_current = assessment_resolver(validated)
        except Exception:
            raise StructureIdentityConflictError() from None
        if not is_current:
            raise StructureSourceBindingError()
        validated_assessments.append(validated)

    first = validated_assessments[0]
    expected_scope = (
        first.case_id,
        first.canonicalization_scheme,
        first.policy_version,
        first.tool_version,
    )
    identity_by_key: dict[str, tuple[str, str]] = {}
    reference_by_locator: dict[tuple[UUID, UUID, str], InputFieldReference] = {}
    identity_by_source: dict[InputFieldReference, tuple[str, str, str, str]] = {}
    sources_by_identity: dict[
        tuple[str, str, str, str],
        set[InputFieldReference],
    ] = {}

    for assessment in validated_assessments:
        scope = (
            assessment.case_id,
            assessment.canonicalization_scheme,
            assessment.policy_version,
            assessment.tool_version,
        )
        if scope != expected_scope:
            raise StructureIdentityScopeError()
        expected_canonical_hash = compute_canonical_sha256(assessment.canonical_isomeric_smiles)
        expected_structure_key = compute_structure_key_sha256(
            canonicalization_scheme=assessment.canonicalization_scheme,
            policy_version=assessment.policy_version,
            tool_version=assessment.tool_version,
            canonical_isomeric_smiles=assessment.canonical_isomeric_smiles,
        )
        if (
            assessment.canonical_sha256 != expected_canonical_hash
            or assessment.structure_key_sha256 != expected_structure_key
        ):
            raise StructureIdentityConflictError()

        key_identity = (assessment.canonical_sha256, assessment.canonical_isomeric_smiles)
        previous_identity = identity_by_key.setdefault(
            assessment.structure_key_sha256,
            key_identity,
        )
        if previous_identity != key_identity:
            raise StructureIdentityConflictError()
        identity_material = (
            assessment.canonicalization_scheme,
            assessment.policy_version,
            assessment.tool_version,
            assessment.canonical_isomeric_smiles,
        )
        locator = (
            assessment.source_reference.case_id,
            assessment.source_reference.snapshot_id,
            assessment.source_reference.field_path,
        )
        previous_reference = reference_by_locator.setdefault(
            locator,
            assessment.source_reference,
        )
        previous_source_identity = identity_by_source.setdefault(
            assessment.source_reference,
            identity_material,
        )
        if (
            previous_reference != assessment.source_reference
            or previous_source_identity != identity_material
        ):
            raise StructureIdentityConflictError()
        sources_by_identity.setdefault(identity_material, set()).add(assessment.source_reference)

    groups: list[CanonicalDuplicateGroup] = []
    for group_identity, sources in sources_by_identity.items():
        if len(sources) < 2:
            continue
        scheme, policy_version, tool_version, canonical_smiles = group_identity
        groups.append(
            CanonicalDuplicateGroup(
                case_id=first.case_id,
                canonicalization_scheme=first.canonicalization_scheme,
                policy_version=first.policy_version,
                tool_version=tool_version,
                canonical_sha256=compute_canonical_sha256(canonical_smiles),
                structure_key_sha256=compute_structure_key_sha256(
                    canonicalization_scheme=scheme,
                    policy_version=policy_version,
                    tool_version=tool_version,
                    canonical_isomeric_smiles=canonical_smiles,
                ),
                source_references=tuple(sorted(sources, key=_source_sort_key)),
            )
        )

    return tuple(sorted(groups, key=lambda item: item.structure_key_sha256))
