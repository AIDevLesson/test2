"""Pin immutable generation versions on every run.

Revision ID: 0002_generation_version_manifest
Revises: 0001_local_persistence
Create Date: 2026-07-14
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_generation_version_manifest"
down_revision: str | Sequence[str] | None = "0001_local_persistence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_LEGACY_PROVIDER_VERSION = "mock-provider-v1"
_LEGACY_DRAFT_TEMPLATE_VERSION = "grounded-mock-v1"
_LEGACY_CLAIM_TEMPLATE_VERSION = "conservative-claim-v1"
_OUTPUT_SCHEMA_VERSION = "draft-v1"


def upgrade() -> None:
    op.add_column(
        "generation_runs",
        sa.Column(
            "provider_version",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text(f"'{_LEGACY_PROVIDER_VERSION}'"),
        ),
    )
    op.add_column(
        "generation_runs",
        sa.Column(
            "draft_template_version",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text(f"'{_LEGACY_DRAFT_TEMPLATE_VERSION}'"),
        ),
    )
    op.add_column(
        "generation_runs",
        sa.Column(
            "claim_template_version",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text(f"'{_LEGACY_CLAIM_TEMPLATE_VERSION}'"),
        ),
    )
    op.add_column(
        "generation_runs",
        sa.Column(
            "output_schema_version",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text(f"'{_OUTPUT_SCHEMA_VERSION}'"),
        ),
    )

    # Explicitly document and enforce the non-destructive legacy classification.
    op.execute(
        "UPDATE generation_runs SET "
        "provider_version = 'mock-provider-v1', "
        "draft_template_version = 'grounded-mock-v1', "
        "claim_template_version = 'conservative-claim-v1', "
        "output_schema_version = 'draft-v1'"
    )

    op.execute(
        "CREATE TRIGGER trg_generation_runs_version_manifest_insert "
        "BEFORE INSERT ON generation_runs FOR EACH ROW "
        "WHEN NOT ("
        "NEW.provider = 'mock' "
        "AND NEW.provider_version = 'mock-provider-v2' "
        "AND NEW.draft_template_version = 'grounded-mock-v2' "
        "AND NEW.claim_template_version = 'conservative-claim-v2' "
        "AND NEW.output_schema_version = 'draft-v1') "
        "BEGIN SELECT RAISE(ABORT, 'invalid_generation_version_manifest'); END"
    )
    op.execute(
        "CREATE TRIGGER trg_generation_runs_provider_immutable "
        "BEFORE UPDATE OF provider ON generation_runs FOR EACH ROW "
        "WHEN OLD.provider IS NOT NEW.provider "
        "BEGIN SELECT RAISE(ABORT, 'immutable_generation_provider'); END"
    )
    op.execute(
        "CREATE TRIGGER trg_generation_runs_versions_immutable "
        "BEFORE UPDATE OF provider_version, draft_template_version, "
        "claim_template_version, output_schema_version ON generation_runs FOR EACH ROW "
        "WHEN OLD.provider_version IS NOT NEW.provider_version "
        "OR OLD.draft_template_version IS NOT NEW.draft_template_version "
        "OR OLD.claim_template_version IS NOT NEW.claim_template_version "
        "OR OLD.output_schema_version IS NOT NEW.output_schema_version "
        "BEGIN SELECT RAISE(ABORT, 'immutable_generation_versions'); END"
    )


def downgrade() -> None:
    raise RuntimeError("Destructive database downgrade is disabled.")
