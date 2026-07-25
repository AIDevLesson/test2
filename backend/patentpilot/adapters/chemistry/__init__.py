"""Local chemistry adapters with no model, network, or filesystem dependency."""

from patentpilot.adapters.chemistry.rdkit_service import RdkitChemistryService

__all__ = ["RdkitChemistryService"]
