from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from patentpilot.adapters.persistence.database import (
    create_session_factory,
    create_sqlite_engine,
)
from patentpilot.adapters.persistence.migrations import upgrade_database
from patentpilot.adapters.persistence.repository import SqlAlchemyUnitOfWorkFactory
from patentpilot.domain.enums import InventionType, PerformanceMetric
from patentpilot.domain.inputs import (
    InputSnapshot,
    UserInventionInput,
    UserPerformanceDatum,
)
from sqlalchemy.engine import Engine

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True, slots=True)
class PersistenceHarness:
    engine: Engine
    factory: SqlAlchemyUnitOfWorkFactory
    project_root: Path
    database_path: Path


@pytest.fixture
def persistence_harness(tmp_path: Path) -> Iterator[PersistenceHarness]:
    database_path = tmp_path / "local-data" / "SYNTH-CASE-persistence.db"
    engine = create_sqlite_engine(
        "sqlite:///./local-data/SYNTH-CASE-persistence.db",
        project_root=tmp_path,
    )
    upgrade_database(engine, project_root=REPOSITORY_ROOT)
    factory = SqlAlchemyUnitOfWorkFactory(create_session_factory(engine), engine)
    harness = PersistenceHarness(
        engine=engine,
        factory=factory,
        project_root=tmp_path,
        database_path=database_path,
    )
    try:
        yield harness
    finally:
        factory.dispose()


def synthetic_snapshot(
    *,
    case_id: UUID | None = None,
    case_version: int = 1,
    now: datetime | None = None,
    title: str = "합성 OLED 발명",
    efficiency: Decimal = Decimal("12.3400"),
) -> InputSnapshot:
    active_case_id = case_id or uuid4()
    active_now = now or datetime(2026, 7, 12, 10, case_version, tzinfo=UTC)
    user_input = UserInventionInput(
        invention_title=title,
        invention_type=InventionType.COMPOSITION,
        technical_field="합성 OLED 재료 기술분야",
        invention_idea="합성 fixture를 위한 OLED 조성물 아이디어",
        problem="합성 fixture의 기술 과제",
        solution="합성 fixture의 해결 수단",
        inventive_features=("합성 특징 A",),
        performance_data=(
            UserPerformanceDatum(
                metric=PerformanceMetric.EFFICIENCY,
                value=efficiency,
                unit="cd/A",
                sample_label="SYNTH-SAMPLE-001",
                measurement_conditions="SYNTH-CONDITION-001",
            ),
        ),
    )
    return InputSnapshot.from_user_input(
        case_id=active_case_id,
        case_version=case_version,
        user_input=user_input,
        snapshot_id=uuid4(),
        created_at=active_now,
    )
