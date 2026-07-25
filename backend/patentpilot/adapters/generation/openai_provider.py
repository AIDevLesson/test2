"""OpenAI-assisted provider that keeps the local grounded contract authoritative."""

from __future__ import annotations

from uuid import UUID

from patentpilot.adapters.generation.mock_provider import GroundedMockDraftProvider
from patentpilot.adapters.generation.openai_assistant import OpenAIContentAssistant
from patentpilot.core.config import RuntimeSettings
from patentpilot.domain import (
    DraftBundle,
    DraftSection,
    InputSnapshot,
    Provenance,
    ProvenanceStatus,
)
from patentpilot.domain.anti_fabrication import validate_anti_fabrication
from patentpilot.ports.generation import DraftGenerationError


class OpenAIAssistedDraftProvider(GroundedMockDraftProvider):
    """Refine grounded prose while rejecting unsupported model output."""

    def __init__(self, settings: RuntimeSettings) -> None:
        self._assistant = OpenAIContentAssistant(settings)

    def generate(self, snapshot: InputSnapshot, *, run_id: UUID) -> DraftBundle:
        title = snapshot.inputs.invention_title.value or ""
        if not title.startswith(("[공개]", "[합성]", "[PUBLIC]", "[SYNTHETIC]")):
            raise DraftGenerationError(
                "OpenAI assistance accepts only explicitly tagged public or synthetic input."
            )
        grounded = super().generate(snapshot, run_id=run_id)
        source = {
            "sections": {
                block.section.value: {
                    "content": block.content,
                    "required_anchors": [assertion.text for assertion in block.assertions],
                }
                for block in grounded.blocks
                if block.section is not DraftSection.CLAIMS and block.content != "[입력 필요]"
            }
        }
        rewritten = self._assistant.rewrite_sections(source)
        blocks = []
        for block in grounded.blocks:
            content = rewritten.get(block.section.value)
            if content is None:
                blocks.append(block)
                continue
            if any(assertion.text not in content for assertion in block.assertions):
                raise DraftGenerationError("OpenAI output dropped a grounded source anchor.")
            blocks.append(
                block.model_copy(
                    update={
                        "content": content,
                        "provenance": Provenance(
                            status=ProvenanceStatus.NEEDS_REVIEW,
                            source_references=block.provenance.source_references,
                        ),
                    }
                )
            )
        result = grounded.model_copy(update={"blocks": tuple(blocks)})
        findings = validate_anti_fabrication(snapshot, result)
        if findings:
            raise DraftGenerationError("OpenAI output failed grounded-output validation.")
        return result
