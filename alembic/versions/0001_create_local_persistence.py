"""Create bounded local persistence tables without destructive operations.

Revision ID: 0001_local_persistence
Revises: None
Create Date: 2026-07-12
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_local_persistence"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "cases",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("jurisdiction", sa.String(length=2), nullable=False),
        sa.Column("document_language", sa.String(length=2), nullable=False),
        sa.Column("strategy", sa.String(length=32), nullable=False),
        sa.Column("created_at_utc", sa.String(length=27), nullable=False),
        sa.Column("updated_at_utc", sa.String(length=27), nullable=False),
        sa.CheckConstraint("length(id) = 36", name="ck_cases_id_length"),
        sa.CheckConstraint("version > 0", name="ck_cases_version_positive"),
        sa.CheckConstraint("status IN ('draft', 'ready')", name="ck_cases_status"),
        sa.CheckConstraint("jurisdiction = 'KR'", name="ck_cases_jurisdiction"),
        sa.CheckConstraint("document_language = 'ko'", name="ck_cases_language"),
        sa.CheckConstraint("strategy = 'registrability_first'", name="ck_cases_strategy"),
        sa.CheckConstraint(
            "title IS NULL OR (length(title) BETWEEN 1 AND 500)",
            name="ck_cases_title_length",
        ),
        sa.CheckConstraint(
            "length(created_at_utc) = 27 AND substr(created_at_utc, 27, 1) = 'Z'",
            name="ck_cases_created_at",
        ),
        sa.CheckConstraint(
            "length(updated_at_utc) = 27 AND substr(updated_at_utc, 27, 1) = 'Z'",
            name="ck_cases_updated_at",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "input_snapshots",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=False),
        sa.Column("case_version", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.String(length=16), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("payload_sha256", sa.String(length=64), nullable=False),
        sa.Column("created_at_utc", sa.String(length=27), nullable=False),
        sa.CheckConstraint("length(id) = 36", name="ck_snapshots_id_length"),
        sa.CheckConstraint("length(case_id) = 36", name="ck_snapshots_case_id_length"),
        sa.CheckConstraint("case_version > 0", name="ck_snapshots_version_positive"),
        sa.CheckConstraint("schema_version = 'input-v1'", name="ck_snapshots_schema"),
        sa.CheckConstraint(
            "length(CAST(payload_json AS BLOB)) <= 24000000",
            name="ck_snapshots_payload_size",
        ),
        sa.CheckConstraint("json_valid(payload_json)", name="ck_snapshots_payload_json"),
        sa.CheckConstraint(
            "length(payload_sha256) = 64 AND payload_sha256 NOT GLOB '*[^0-9a-f]*'",
            name="ck_snapshots_payload_sha256",
        ),
        sa.CheckConstraint(
            "length(created_at_utc) = 27 AND substr(created_at_utc, 27, 1) = 'Z'",
            name="ck_snapshots_created_at",
        ),
        sa.ForeignKeyConstraint(("case_id",), ("cases.id",), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id", "case_version", name="uq_snapshots_case_version"),
        sa.UniqueConstraint("id", "case_id", "case_version", name="uq_snapshots_scope"),
    )
    op.create_index(
        "ix_input_snapshots_case_version",
        "input_snapshots",
        ["case_id", sa.text("case_version DESC")],
        unique=False,
    )

    op.create_table(
        "generation_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=False),
        sa.Column("snapshot_id", sa.String(length=36), nullable=False),
        sa.Column("case_version", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at_utc", sa.String(length=27), nullable=False),
        sa.Column("updated_at_utc", sa.String(length=27), nullable=False),
        sa.CheckConstraint("length(id) = 36", name="ck_runs_id_length"),
        sa.CheckConstraint("length(case_id) = 36", name="ck_runs_case_id_length"),
        sa.CheckConstraint("length(snapshot_id) = 36", name="ck_runs_snapshot_id_length"),
        sa.CheckConstraint("case_version > 0", name="ck_runs_case_version_positive"),
        sa.CheckConstraint("provider = 'mock'", name="ck_runs_provider"),
        sa.CheckConstraint(
            "status IN ('pending', 'generated', 'validation_failed', 'validated', "
            "'export_failed', 'exported')",
            name="ck_runs_status",
        ),
        sa.CheckConstraint(
            "length(created_at_utc) = 27 AND substr(created_at_utc, 27, 1) = 'Z'",
            name="ck_runs_created_at",
        ),
        sa.CheckConstraint(
            "length(updated_at_utc) = 27 AND substr(updated_at_utc, 27, 1) = 'Z'",
            name="ck_runs_updated_at",
        ),
        sa.ForeignKeyConstraint(
            ("snapshot_id", "case_id", "case_version"),
            (
                "input_snapshots.id",
                "input_snapshots.case_id",
                "input_snapshots.case_version",
            ),
            name="fk_runs_snapshot_scope",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "case_id", "snapshot_id", "case_version", name="uq_runs_scope"),
    )
    op.create_index(
        "ix_generation_runs_case_created",
        "generation_runs",
        ["case_id", "created_at_utc"],
        unique=False,
    )
    op.create_index(
        "uq_generation_runs_pending_snapshot_provider",
        "generation_runs",
        ["snapshot_id", "provider"],
        unique=True,
        sqlite_where=sa.text("status = 'pending'"),
    )

    op.create_table(
        "validation_findings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=False),
        sa.Column("snapshot_id", sa.String(length=36), nullable=False),
        sa.Column("case_version", sa.Integer(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("rule_id", sa.String(length=200), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("field_path", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=200), nullable=False),
        sa.Column("safe_message", sa.String(length=500), nullable=False),
        sa.Column("generation_blocked", sa.Boolean(), nullable=False),
        sa.Column("user_confirmation_required", sa.Boolean(), nullable=False),
        sa.Column("created_at_utc", sa.String(length=27), nullable=False),
        sa.CheckConstraint("length(id) = 36", name="ck_findings_id_length"),
        sa.CheckConstraint("ordinal >= 0", name="ck_findings_ordinal"),
        sa.CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low')",
            name="ck_findings_severity",
        ),
        sa.CheckConstraint(
            "generation_blocked IN (0, 1) AND user_confirmation_required IN (0, 1)",
            name="ck_findings_boolean_values",
        ),
        sa.CheckConstraint(
            "((severity IN ('critical', 'high')) AND generation_blocked = 1) "
            "OR ((severity IN ('medium', 'low')) AND generation_blocked = 0)",
            name="ck_findings_blocking_severity",
        ),
        sa.CheckConstraint("length(rule_id) BETWEEN 3 AND 200", name="ck_findings_rule_id_length"),
        sa.CheckConstraint(
            "length(field_path) BETWEEN 1 AND 200", name="ck_findings_field_path_length"
        ),
        sa.CheckConstraint("length(code) BETWEEN 3 AND 200", name="ck_findings_code_length"),
        sa.CheckConstraint(
            "length(safe_message) BETWEEN 1 AND 500", name="ck_findings_message_length"
        ),
        sa.CheckConstraint(
            "length(created_at_utc) = 27 AND substr(created_at_utc, 27, 1) = 'Z'",
            name="ck_findings_created_at",
        ),
        sa.ForeignKeyConstraint(
            ("run_id", "case_id", "snapshot_id", "case_version"),
            (
                "generation_runs.id",
                "generation_runs.case_id",
                "generation_runs.snapshot_id",
                "generation_runs.case_version",
            ),
            name="fk_findings_run_scope",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id", "ordinal", name="uq_findings_run_ordinal"),
    )
    op.create_index(
        "ix_validation_findings_run",
        "validation_findings",
        ["run_id", "ordinal"],
        unique=False,
    )

    op.create_table(
        "document_artifacts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=False),
        sa.Column("snapshot_id", sa.String(length=36), nullable=False),
        sa.Column("case_version", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("relative_path", sa.String(length=500), nullable=True),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("error_code", sa.String(length=200), nullable=True),
        sa.Column("created_at_utc", sa.String(length=27), nullable=False),
        sa.Column("updated_at_utc", sa.String(length=27), nullable=False),
        sa.CheckConstraint("length(id) = 36", name="ck_artifacts_id_length"),
        sa.CheckConstraint("kind = 'docx'", name="ck_artifacts_kind"),
        sa.CheckConstraint(
            "status IN ('pending', 'failed', 'completed')", name="ck_artifacts_status"
        ),
        sa.CheckConstraint(
            "relative_path IS NULL OR length(relative_path) BETWEEN 1 AND 500",
            name="ck_artifacts_relative_path_length",
        ),
        sa.CheckConstraint(
            "sha256 IS NULL OR (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*')",
            name="ck_artifacts_sha256",
        ),
        sa.CheckConstraint(
            "error_code IS NULL OR length(error_code) BETWEEN 3 AND 200",
            name="ck_artifacts_error_code_length",
        ),
        sa.CheckConstraint(
            "(status = 'pending' AND relative_path IS NULL AND sha256 IS NULL "
            "AND error_code IS NULL) OR "
            "(status = 'failed' AND relative_path IS NULL AND sha256 IS NULL "
            "AND error_code IS NOT NULL) OR "
            "(status = 'completed' AND relative_path IS NOT NULL AND sha256 IS NOT NULL "
            "AND error_code IS NULL)",
            name="ck_artifacts_status_shape",
        ),
        sa.CheckConstraint(
            "length(created_at_utc) = 27 AND substr(created_at_utc, 27, 1) = 'Z'",
            name="ck_artifacts_created_at",
        ),
        sa.CheckConstraint(
            "length(updated_at_utc) = 27 AND substr(updated_at_utc, 27, 1) = 'Z'",
            name="ck_artifacts_updated_at",
        ),
        sa.ForeignKeyConstraint(
            ("run_id", "case_id", "snapshot_id", "case_version"),
            (
                "generation_runs.id",
                "generation_runs.case_id",
                "generation_runs.snapshot_id",
                "generation_runs.case_version",
            ),
            name="fk_artifacts_run_scope",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_document_artifacts_run",
        "document_artifacts",
        ["run_id", "created_at_utc"],
        unique=False,
    )

    op.execute(
        "CREATE TRIGGER trg_input_snapshots_no_update "
        "BEFORE UPDATE ON input_snapshots FOR EACH ROW "
        "BEGIN SELECT RAISE(ABORT, 'immutable_snapshot'); END"
    )
    op.execute(
        "CREATE TRIGGER trg_input_snapshots_no_delete "
        "BEFORE DELETE ON input_snapshots FOR EACH ROW "
        "BEGIN SELECT RAISE(ABORT, 'immutable_snapshot'); END"
    )


def downgrade() -> None:
    raise RuntimeError("Destructive database downgrade is disabled.")
