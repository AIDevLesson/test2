from __future__ import annotations

import pytest
from patentpilot.adapters.documents import DocxDocumentExporter
from patentpilot.adapters.generation import (
    ConservativeClaimService,
    GroundedMockDraftProvider,
    LegacyConservativeClaimService,
    LegacyGroundedMockDraftProvider,
)
from patentpilot.application.generation_profiles import (
    GenerationPipeline,
    GenerationProfileRegistry,
)
from patentpilot.domain.generation_versions import (
    CURRENT_GENERATION_VERSION_MANIFEST,
    LEGACY_GENERATION_VERSION_MANIFEST,
)


def _current_pipeline() -> GenerationPipeline:
    return GenerationPipeline(
        version_manifest=CURRENT_GENERATION_VERSION_MANIFEST,
        provider=GroundedMockDraftProvider(),
        claims=ConservativeClaimService(),
        exporter=DocxDocumentExporter(),
    )


def _legacy_pipeline() -> GenerationPipeline:
    return GenerationPipeline(
        version_manifest=LEGACY_GENERATION_VERSION_MANIFEST,
        provider=LegacyGroundedMockDraftProvider(),
        claims=LegacyConservativeClaimService(),
        exporter=DocxDocumentExporter(version_manifest=LEGACY_GENERATION_VERSION_MANIFEST),
    )


def test_registry_accepts_only_coherent_current_and_legacy_profiles() -> None:
    current = _current_pipeline()
    legacy = _legacy_pipeline()

    registry = GenerationProfileRegistry(current, legacy)

    assert registry.current is current
    assert registry.resolve(CURRENT_GENERATION_VERSION_MANIFEST) is current
    assert registry.resolve(LEGACY_GENERATION_VERSION_MANIFEST) is legacy


def test_pipeline_rejects_each_cross_wired_legacy_component() -> None:
    current = _current_pipeline()
    legacy = _legacy_pipeline()

    with pytest.raises(ValueError, match="exact manifest"):
        GenerationPipeline(
            version_manifest=CURRENT_GENERATION_VERSION_MANIFEST,
            provider=legacy.provider,
            claims=current.claims,
            exporter=current.exporter,
        )
    with pytest.raises(ValueError, match="exact manifest"):
        GenerationPipeline(
            version_manifest=CURRENT_GENERATION_VERSION_MANIFEST,
            provider=current.provider,
            claims=legacy.claims,
            exporter=current.exporter,
        )
    with pytest.raises(ValueError, match="exact manifest"):
        GenerationPipeline(
            version_manifest=CURRENT_GENERATION_VERSION_MANIFEST,
            provider=current.provider,
            claims=current.claims,
            exporter=legacy.exporter,
        )
