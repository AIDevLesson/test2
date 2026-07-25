"""Immutable, supported generation-version manifests.

A generation run is reproducible only when every generator boundary is pinned as
one coherent version set. Individual version strings must never be mixed.
"""

from __future__ import annotations

from dataclasses import dataclass

from patentpilot.domain.enums import ProviderKind

MOCK_PROVIDER_VERSION_V1 = "mock-provider-v1"
MOCK_PROVIDER_VERSION_V2 = "mock-provider-v2"
DRAFT_TEMPLATE_VERSION_V1 = "grounded-mock-v1"
DRAFT_TEMPLATE_VERSION_V2 = "grounded-mock-v2"
CLAIM_TEMPLATE_VERSION_V1 = "conservative-claim-v1"
CLAIM_TEMPLATE_VERSION_V2 = "conservative-claim-v2"
OUTPUT_SCHEMA_VERSION_V1 = "draft-v1"


@dataclass(frozen=True, slots=True)
class GenerationVersionManifest:
    """One indivisible, supported set of generation implementation versions."""

    provider: ProviderKind
    provider_version: str
    draft_template_version: str
    claim_template_version: str
    output_schema_version: str

    def __post_init__(self) -> None:
        values = (
            self.provider,
            self.provider_version,
            self.draft_template_version,
            self.claim_template_version,
            self.output_schema_version,
        )
        if values not in _SUPPORTED_VERSION_TUPLES:
            raise ValueError("Unsupported or mixed generation version manifest.")


_LEGACY_VERSION_TUPLE = (
    ProviderKind.MOCK,
    MOCK_PROVIDER_VERSION_V1,
    DRAFT_TEMPLATE_VERSION_V1,
    CLAIM_TEMPLATE_VERSION_V1,
    OUTPUT_SCHEMA_VERSION_V1,
)
_CURRENT_VERSION_TUPLE = (
    ProviderKind.MOCK,
    MOCK_PROVIDER_VERSION_V2,
    DRAFT_TEMPLATE_VERSION_V2,
    CLAIM_TEMPLATE_VERSION_V2,
    OUTPUT_SCHEMA_VERSION_V1,
)
_SUPPORTED_VERSION_TUPLES = frozenset({_LEGACY_VERSION_TUPLE, _CURRENT_VERSION_TUPLE})

LEGACY_GENERATION_VERSION_MANIFEST = GenerationVersionManifest(*_LEGACY_VERSION_TUPLE)
CURRENT_GENERATION_VERSION_MANIFEST = GenerationVersionManifest(*_CURRENT_VERSION_TUPLE)
