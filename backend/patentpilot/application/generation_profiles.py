"""Exact generation-version profile registry with no latest-version fallback."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from patentpilot.application.errors import GenerationVersionUnsupportedError
from patentpilot.domain.generation_versions import (
    CURRENT_GENERATION_VERSION_MANIFEST,
    LEGACY_GENERATION_VERSION_MANIFEST,
    GenerationVersionManifest,
)
from patentpilot.ports.documents import DocumentExporter
from patentpilot.ports.generation import ClaimService, DraftProvider


@dataclass(frozen=True, slots=True)
class GenerationPipeline:
    """One coherent implementation capsule for an exact persisted manifest."""

    version_manifest: GenerationVersionManifest
    provider: DraftProvider
    claims: ClaimService
    exporter: DocumentExporter

    def __post_init__(self) -> None:
        components = (self.provider, self.claims, self.exporter)
        if any(
            getattr(component, "version_manifest", None) != self.version_manifest
            for component in components
        ):
            raise ValueError("Every generation pipeline component must match the exact manifest.")


class GenerationProfileRegistry:
    """Resolve only exact manifests; aliases and partial matches are forbidden."""

    def __init__(
        self,
        current: GenerationPipeline,
        legacy: GenerationPipeline | None = None,
    ) -> None:
        if current.version_manifest != CURRENT_GENERATION_VERSION_MANIFEST:
            raise ValueError("The current generation pipeline manifest is invalid.")
        profiles: dict[GenerationVersionManifest, GenerationPipeline] = {
            current.version_manifest: current
        }
        if legacy is not None:
            if legacy.version_manifest != LEGACY_GENERATION_VERSION_MANIFEST:
                raise ValueError("The legacy generation pipeline manifest is invalid.")
            profiles[legacy.version_manifest] = legacy
        self._profiles: Mapping[GenerationVersionManifest, GenerationPipeline] = MappingProxyType(
            profiles
        )
        self._current = current

    @property
    def current(self) -> GenerationPipeline:
        return self._current

    def resolve(self, manifest: GenerationVersionManifest) -> GenerationPipeline:
        try:
            return self._profiles[manifest]
        except KeyError:
            raise GenerationVersionUnsupportedError() from None
