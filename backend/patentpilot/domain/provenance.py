"""Provenance and non-secret source-reference contracts."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from patentpilot.domain.base import (
    MAX_IDENTIFIER_LENGTH,
    SHA256_PATTERN,
    DomainModel,
    require_non_blank,
)
from patentpilot.domain.enums import ProvenanceStatus

FIELD_PATH_PATTERN = r"^/(?:[A-Za-z0-9_.~-]+)(?:/[A-Za-z0-9_.~-]+)*$"


class InputFieldReference(DomainModel):
    kind: Literal["input_snapshot_field"] = "input_snapshot_field"
    case_id: UUID
    snapshot_id: UUID
    field_path: str = Field(max_length=MAX_IDENTIFIER_LENGTH, pattern=FIELD_PATH_PATTERN)
    value_sha256: str = Field(pattern=SHA256_PATTERN)

    @field_validator("field_path")
    @classmethod
    def validate_field_path(cls, value: str) -> str:
        return require_non_blank(value)


class VerifiedSourceReference(DomainModel):
    kind: Literal["verified_source_record"] = "verified_source_record"
    case_id: UUID
    source_record_id: UUID
    locator_sha256: str = Field(pattern=SHA256_PATTERN)


SourceReference = Annotated[
    InputFieldReference | VerifiedSourceReference,
    Field(discriminator="kind"),
]

InputReferenceResolver = Callable[[InputFieldReference], bool]
VerifiedSourceResolver = Callable[[VerifiedSourceReference], bool]


class Provenance(DomainModel):
    status: ProvenanceStatus
    source_references: tuple[SourceReference, ...] = Field(default=(), max_length=100)

    @model_validator(mode="after")
    def validate_terminal_source(self) -> Provenance:
        references = self.source_references
        if self.status in {
            ProvenanceStatus.MISSING_INPUT,
            ProvenanceStatus.MODEL_SUGGESTED,
        }:
            if references:
                raise ValueError(f"{self.status.value} provenance cannot carry source references.")
            return self
        if self.status is ProvenanceStatus.USER_CONFIRMED:
            if not references or not all(
                isinstance(reference, InputFieldReference) for reference in references
            ):
                raise ValueError("User-confirmed provenance requires only input references.")
            return self
        if self.status is ProvenanceStatus.SOURCE_GROUNDED:
            if not references or not all(
                isinstance(reference, VerifiedSourceReference) for reference in references
            ):
                raise ValueError(
                    "Source-grounded provenance requires only verified source references."
                )
            return self
        if references and not (
            all(isinstance(reference, InputFieldReference) for reference in references)
            or all(isinstance(reference, VerifiedSourceReference) for reference in references)
        ):
            raise ValueError("Needs-review provenance cannot mix reference kinds.")
        return self

    def has_input_reference(self, case_id: UUID, snapshot_id: UUID) -> bool:
        return any(
            isinstance(reference, InputFieldReference)
            and reference.case_id == case_id
            and reference.snapshot_id == snapshot_id
            for reference in self.source_references
        )

    def has_terminal_support(
        self,
        case_id: UUID,
        snapshot_id: UUID,
        *,
        input_reference_resolver: InputReferenceResolver | None = None,
        verified_source_resolver: VerifiedSourceResolver | None = None,
    ) -> bool:
        if self.status is ProvenanceStatus.USER_CONFIRMED:
            if input_reference_resolver is None:
                return False
            return any(
                isinstance(reference, InputFieldReference)
                and reference.case_id == case_id
                and reference.snapshot_id == snapshot_id
                and input_reference_resolver(reference)
                for reference in self.source_references
            )
        if self.status is ProvenanceStatus.SOURCE_GROUNDED:
            if verified_source_resolver is None:
                return False
            return any(
                isinstance(reference, VerifiedSourceReference)
                and reference.case_id == case_id
                and verified_source_resolver(reference)
                for reference in self.source_references
            )
        return False
