from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

import pytest
from patentpilot.adapters.chemistry import RdkitChemistryService
from patentpilot.domain.inputs import InputSnapshot, StructureInput, UserInventionInput

CASE_ID = UUID("00000000-0000-0000-0000-000000000401")
SNAPSHOT_ID = UUID("00000000-0000-0000-0000-000000000402")

SnapshotFactory = Callable[..., InputSnapshot]


@pytest.fixture
def chemistry_service() -> RdkitChemistryService:
    return RdkitChemistryService()


@pytest.fixture
def chemistry_snapshot_factory() -> SnapshotFactory:
    def make_snapshot(
        smiles: str | None = "CCO",
        *,
        case_id: UUID = CASE_ID,
        snapshot_id: UUID = SNAPSHOT_ID,
    ) -> InputSnapshot:
        user_input = UserInventionInput(
            structure=None if smiles is None else StructureInput(smiles=smiles)
        )
        return InputSnapshot.from_user_input(
            case_id=case_id,
            case_version=1,
            snapshot_id=snapshot_id,
            created_at=datetime(2099, 4, 1, tzinfo=UTC),
            user_input=user_input,
        )

    return make_snapshot
