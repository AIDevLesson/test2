"""Local draft provider adapters."""

from patentpilot.adapters.generation.claim_service import ConservativeClaimService
from patentpilot.adapters.generation.legacy_claim_service import LegacyConservativeClaimService
from patentpilot.adapters.generation.legacy_mock_provider import LegacyGroundedMockDraftProvider
from patentpilot.adapters.generation.mock_provider import GroundedMockDraftProvider

__all__ = [
    "ConservativeClaimService",
    "GroundedMockDraftProvider",
    "LegacyConservativeClaimService",
    "LegacyGroundedMockDraftProvider",
]
