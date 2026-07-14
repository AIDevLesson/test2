"""Shared persistence-independent domain primitives."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections.abc import Mapping
from enum import Enum
from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, Field

MAX_IDENTIFIER_LENGTH = 200
MAX_SHORT_TEXT_LENGTH = 500
MAX_TEXT_LENGTH = 20_000
MAX_SMILES_LENGTH = 10_000
MAX_COLLECTION_LENGTH = 100
MAX_ASSERTIONS_PER_BLOCK = 50
MAX_CLAIMS_PER_DRAFT = 30
MAX_INVENTIVE_FEATURES_FOR_CLAIM_DRAFT = MAX_CLAIMS_PER_DRAFT - 1
MAX_LIMITATIONS_PER_CLAIM = 30
MAX_ASSERTION_TEXT_LENGTH = 5_000
MAX_CLAIM_TEXT_LENGTH = 10_000
MAX_LIMITATION_TEXT_LENGTH = 5_000
MAX_DRAFT_AGGREGATE_TEXT_LENGTH = 500_000
MAX_DRAFT_AGGREGATE_NODES = 1_000
MAX_DRAFT_AGGREGATE_REFERENCES = 10_000
SHA256_PATTERN = r"^[0-9a-f]{64}$"
StrictPositiveInt = Annotated[int, Field(strict=True, gt=0)]
StrictSectionSequence = Annotated[int, Field(strict=True, ge=1, le=8)]
FORBIDDEN_BLANK_GLYPHS = frozenset({"\u115f", "\u1160", "\u3164", "\uffa0"})
DEFAULT_IGNORABLE_RANGES = (
    (0x034F, 0x034F),
    (0x17B4, 0x17B5),
    (0x180B, 0x180F),
    (0xFE00, 0xFE0F),
    (0xE0000, 0xE0FFF),
)


class DomainModel(BaseModel):
    """Strict frozen base; tuple fields provide deep collection immutability."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
        hide_input_in_errors=True,
        revalidate_instances="always",
    )

    def model_copy(
        self,
        *,
        update: Mapping[str, Any] | None = None,
        deep: bool = False,
    ) -> Self:
        if update:
            raise TypeError("Domain models must be reconstructed through full validation.")
        return super().model_copy(deep=deep)


def require_non_blank(value: str) -> str:
    """Reject blank input without silently rewriting patent text."""

    for character in value:
        if character in FORBIDDEN_BLANK_GLYPHS:
            raise ValueError("Text contains a forbidden invisible filler character.")
        codepoint = ord(character)
        if any(start <= codepoint <= end for start, end in DEFAULT_IGNORABLE_RANGES):
            raise ValueError("Text contains a forbidden default-ignorable character.")
        category = unicodedata.category(character)
        if category in {"Cf", "Cs", "Cn"}:
            raise ValueError("Text contains a forbidden Unicode control character.")
        if category == "Cc" and character not in {"\t", "\n", "\r"}:
            raise ValueError("Text contains a forbidden Unicode control character.")
    if not unicodedata.normalize("NFKC", value).strip():
        raise ValueError("Text must not be blank.")
    return value


def require_substantive_text(value: str) -> str:
    """Require visible letter-or-number content at patent-text boundaries."""

    require_non_blank(value)
    normalized = unicodedata.normalize("NFKC", value)
    if not any(character.isalnum() for character in normalized):
        raise ValueError("Text must contain a visible letter or number.")
    return value


def value_sha256(value: Any) -> str:
    """Return a stable digest without retaining confidential values in references."""

    def default(item: object) -> str:
        if isinstance(item, Enum):
            return str(item.value)
        return str(item)

    serialized = json.dumps(
        value,
        default=default,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def text_for_matching(value: Any) -> str:
    """Flatten supported immutable input values for conservative source matching."""

    if value is None:
        return ""
    if isinstance(value, BaseModel):
        return " ".join(
            text_for_matching(item) for item in value.model_dump(mode="python").values()
        )
    if isinstance(value, (tuple, list)):
        return " ".join(text_for_matching(item) for item in value)
    if isinstance(value, Enum):
        return str(value.value)
    return str(value)
