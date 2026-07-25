from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from patentpilot.domain import (
    MISSING_INPUT_MARKER,
    DraftBlock,
    DraftBundle,
    DraftSection,
    InputSnapshot,
    InventionType,
    Provenance,
    ProvenanceStatus,
    UserInventionInput,
)

CASE_ID = UUID("00000000-0000-0000-0000-000000000101")
SNAPSHOT_ID = UUID("00000000-0000-0000-0000-000000000102")
RUN_ID = UUID("00000000-0000-0000-0000-000000000103")

SnapshotFactory = Callable[..., InputSnapshot]
BlocksFactory = Callable[..., tuple[DraftBlock, ...]]
BundleFactory = Callable[..., DraftBundle]


@pytest.fixture
def snapshot_factory() -> SnapshotFactory:
    def make_snapshot(**overrides: Any) -> InputSnapshot:
        payload: dict[str, Any] = {
            "invention_title": "명시적 합성 테스트 발명",
            "invention_type": InventionType.COMPOSITION,
            "technical_field": "합성 테스트 기술분야",
            "invention_idea": "합성 테스트 발명 아이디어",
            "problem": "합성 테스트 해결과제",
            "solution": "합성 테스트 해결수단",
            "inventive_features": ("합성 특징 A",),
        }
        payload.update(overrides)
        user_input = UserInventionInput.model_validate(payload)
        return InputSnapshot.from_user_input(
            case_id=CASE_ID,
            case_version=1,
            snapshot_id=SNAPSHOT_ID,
            created_at=datetime(2099, 1, 1, tzinfo=UTC),
            user_input=user_input,
        )

    return make_snapshot


@pytest.fixture
def blocks_factory() -> BlocksFactory:
    def make_blocks(
        snapshot: InputSnapshot,
        *,
        changes: dict[DraftSection, dict[str, object]] | None = None,
    ) -> tuple[DraftBlock, ...]:
        content_by_section = {
            DraftSection.INVENTION_TITLE: "합성 테스트 발명 명칭",
            DraftSection.TECHNICAL_FIELD: "합성 테스트 기술분야 설명",
            DraftSection.BACKGROUND: MISSING_INPUT_MARKER,
            DraftSection.PROBLEM: "합성 테스트 해결과제 설명",
            DraftSection.SOLUTION: "합성 테스트 해결수단 설명",
            DraftSection.EFFECTS: MISSING_INPUT_MARKER,
            DraftSection.EXAMPLES: MISSING_INPUT_MARKER,
            DraftSection.CLAIMS: MISSING_INPUT_MARKER,
        }
        blocks: list[DraftBlock] = []
        for sequence, section in enumerate(DraftSection, start=1):
            content = content_by_section[section]
            provenance = Provenance(
                status=(
                    ProvenanceStatus.MISSING_INPUT
                    if content == MISSING_INPUT_MARKER
                    else ProvenanceStatus.MODEL_SUGGESTED
                )
            )
            payload: dict[str, object] = {
                "block_id": UUID(int=200 + sequence),
                "case_id": snapshot.case_id,
                "snapshot_id": snapshot.snapshot_id,
                "run_id": RUN_ID,
                "section": section,
                "sequence": sequence,
                "content": content,
                "provenance": provenance,
            }
            if changes and section in changes:
                payload.update(changes[section])
            blocks.append(DraftBlock.model_validate(payload))
        return tuple(blocks)

    return make_blocks


@pytest.fixture
def bundle_factory(blocks_factory: BlocksFactory) -> BundleFactory:
    def make_bundle(
        snapshot: InputSnapshot,
        *,
        changes: dict[DraftSection, dict[str, object]] | None = None,
        invention_type: InventionType | None = None,
    ) -> DraftBundle:
        blocks = blocks_factory(snapshot, changes=changes)
        resolved_invention_type = invention_type or snapshot.inputs.invention_type.value
        if resolved_invention_type is None:
            raise ValueError("Synthetic draft fixtures require an invention type.")
        generation_references = tuple(
            reference
            for field_name in (
                "invention_type",
                "technical_field",
                "invention_idea",
                "problem",
                "solution",
                "inventive_features",
            )
            for reference in getattr(snapshot.inputs, field_name).provenance.source_references
        )
        return DraftBundle(
            case_id=snapshot.case_id,
            snapshot_id=snapshot.snapshot_id,
            run_id=RUN_ID,
            invention_type=resolved_invention_type,
            generation_input_references=generation_references,
            blocks=blocks,
        )

    return make_bundle
