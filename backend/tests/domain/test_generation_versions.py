from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from patentpilot.domain.enums import ProviderKind
from patentpilot.domain.generation_versions import (
    CLAIM_TEMPLATE_VERSION_V2,
    CURRENT_GENERATION_VERSION_MANIFEST,
    DRAFT_TEMPLATE_VERSION_V1,
    DRAFT_TEMPLATE_VERSION_V2,
    MOCK_PROVIDER_VERSION_V2,
    OUTPUT_SCHEMA_VERSION_V1,
    GenerationVersionManifest,
)


def test_generation_version_manifest_is_immutable_and_exact() -> None:
    assert CURRENT_GENERATION_VERSION_MANIFEST == GenerationVersionManifest(
        provider=ProviderKind.MOCK,
        provider_version=MOCK_PROVIDER_VERSION_V2,
        draft_template_version=DRAFT_TEMPLATE_VERSION_V2,
        claim_template_version=CLAIM_TEMPLATE_VERSION_V2,
        output_schema_version=OUTPUT_SCHEMA_VERSION_V1,
    )

    with pytest.raises(FrozenInstanceError):
        CURRENT_GENERATION_VERSION_MANIFEST.provider_version = "mock-provider-v1"  # type: ignore[misc]


def test_generation_version_manifest_rejects_mixed_versions() -> None:
    with pytest.raises(ValueError, match="Unsupported or mixed"):
        GenerationVersionManifest(
            provider=ProviderKind.MOCK,
            provider_version=MOCK_PROVIDER_VERSION_V2,
            draft_template_version=DRAFT_TEMPLATE_VERSION_V1,
            claim_template_version=CLAIM_TEMPLATE_VERSION_V2,
            output_schema_version=OUTPUT_SCHEMA_VERSION_V1,
        )
