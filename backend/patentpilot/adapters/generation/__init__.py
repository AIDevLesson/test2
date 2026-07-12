"""Local draft provider adapters."""

from patentpilot.adapters.generation.claim_service import ConservativeClaimService
from patentpilot.adapters.generation.mock_provider import GroundedMockDraftProvider

__all__ = ["ConservativeClaimService", "GroundedMockDraftProvider"]
