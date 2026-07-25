"""Bounded SQLAlchemy 2.0 rows for local SQLite persistence."""

from __future__ import annotations

from patentpilot.adapters.persistence.serialization import MAX_SNAPSHOT_JSON_BYTES
from patentpilot.domain.base import MAX_IDENTIFIER_LENGTH, MAX_SHORT_TEXT_LENGTH
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

UUID_LENGTH = 36
UTC_TIMESTAMP_LENGTH = 27
SHA256_LENGTH = 64
GENERATION_VERSION_LENGTH = 64


class PersistenceBase(DeclarativeBase):
    pass


class CaseRow(PersistenceBase):
    __tablename__ = "cases"
    __table_args__ = (
        CheckConstraint("length(id) = 36", name="ck_cases_id_length"),
        CheckConstraint("version > 0", name="ck_cases_version_positive"),
        CheckConstraint("status IN ('draft', 'ready')", name="ck_cases_status"),
        CheckConstraint("jurisdiction = 'KR'", name="ck_cases_jurisdiction"),
        CheckConstraint("document_language = 'ko'", name="ck_cases_language"),
        CheckConstraint("strategy = 'registrability_first'", name="ck_cases_strategy"),
        CheckConstraint(
            "title IS NULL OR (length(title) BETWEEN 1 AND 500)",
            name="ck_cases_title_length",
        ),
        CheckConstraint(
            "length(created_at_utc) = 27 AND substr(created_at_utc, 27, 1) = 'Z'",
            name="ck_cases_created_at",
        ),
        CheckConstraint(
            "length(updated_at_utc) = 27 AND substr(updated_at_utc, 27, 1) = 'Z'",
            name="ck_cases_updated_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(UUID_LENGTH), primary_key=True)
    title: Mapped[str | None] = mapped_column(String(MAX_SHORT_TEXT_LENGTH), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(2), nullable=False)
    document_language: Mapped[str] = mapped_column(String(2), nullable=False)
    strategy: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at_utc: Mapped[str] = mapped_column(String(UTC_TIMESTAMP_LENGTH), nullable=False)
    updated_at_utc: Mapped[str] = mapped_column(String(UTC_TIMESTAMP_LENGTH), nullable=False)


class InputSnapshotRow(PersistenceBase):
    __tablename__ = "input_snapshots"
    __table_args__ = (
        UniqueConstraint("case_id", "case_version", name="uq_snapshots_case_version"),
        UniqueConstraint("id", "case_id", "case_version", name="uq_snapshots_scope"),
        CheckConstraint("length(id) = 36", name="ck_snapshots_id_length"),
        CheckConstraint("length(case_id) = 36", name="ck_snapshots_case_id_length"),
        CheckConstraint("case_version > 0", name="ck_snapshots_version_positive"),
        CheckConstraint("schema_version = 'input-v1'", name="ck_snapshots_schema"),
        CheckConstraint(
            f"length(CAST(payload_json AS BLOB)) <= {MAX_SNAPSHOT_JSON_BYTES}",
            name="ck_snapshots_payload_size",
        ),
        CheckConstraint("json_valid(payload_json)", name="ck_snapshots_payload_json"),
        CheckConstraint(
            "length(payload_sha256) = 64 AND payload_sha256 NOT GLOB '*[^0-9a-f]*'",
            name="ck_snapshots_payload_sha256",
        ),
        CheckConstraint(
            "length(created_at_utc) = 27 AND substr(created_at_utc, 27, 1) = 'Z'",
            name="ck_snapshots_created_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(UUID_LENGTH), primary_key=True)
    case_id: Mapped[str] = mapped_column(
        String(UUID_LENGTH), ForeignKey("cases.id", ondelete="RESTRICT"), nullable=False
    )
    case_version: Mapped[int] = mapped_column(Integer, nullable=False)
    schema_version: Mapped[str] = mapped_column(String(16), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(SHA256_LENGTH), nullable=False)
    created_at_utc: Mapped[str] = mapped_column(String(UTC_TIMESTAMP_LENGTH), nullable=False)


Index(
    "ix_input_snapshots_case_version",
    InputSnapshotRow.case_id,
    InputSnapshotRow.case_version.desc(),
)


class GenerationRunRow(PersistenceBase):
    __tablename__ = "generation_runs"
    __table_args__ = (
        ForeignKeyConstraint(
            ("snapshot_id", "case_id", "case_version"),
            ("input_snapshots.id", "input_snapshots.case_id", "input_snapshots.case_version"),
            name="fk_runs_snapshot_scope",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "case_id", "snapshot_id", "case_version", name="uq_runs_scope"),
        CheckConstraint("length(id) = 36", name="ck_runs_id_length"),
        CheckConstraint("length(case_id) = 36", name="ck_runs_case_id_length"),
        CheckConstraint("length(snapshot_id) = 36", name="ck_runs_snapshot_id_length"),
        CheckConstraint("case_version > 0", name="ck_runs_case_version_positive"),
        CheckConstraint("provider = 'mock'", name="ck_runs_provider"),
        CheckConstraint(
            "((provider_version = 'mock-provider-v1' "
            "AND draft_template_version = 'grounded-mock-v1' "
            "AND claim_template_version = 'conservative-claim-v1' "
            "AND output_schema_version = 'draft-v1') OR "
            "(provider_version = 'mock-provider-v2' "
            "AND draft_template_version = 'grounded-mock-v2' "
            "AND claim_template_version = 'conservative-claim-v2' "
            "AND output_schema_version = 'draft-v1'))",
            name="ck_runs_version_manifest",
        ),
        CheckConstraint(
            "status IN ('pending', 'generated', 'validation_failed', 'validated', "
            "'export_failed', 'exported')",
            name="ck_runs_status",
        ),
        CheckConstraint(
            "length(created_at_utc) = 27 AND substr(created_at_utc, 27, 1) = 'Z'",
            name="ck_runs_created_at",
        ),
        CheckConstraint(
            "length(updated_at_utc) = 27 AND substr(updated_at_utc, 27, 1) = 'Z'",
            name="ck_runs_updated_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(UUID_LENGTH), primary_key=True)
    case_id: Mapped[str] = mapped_column(String(UUID_LENGTH), nullable=False)
    snapshot_id: Mapped[str] = mapped_column(String(UUID_LENGTH), nullable=False)
    case_version: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(16), nullable=False)
    provider_version: Mapped[str] = mapped_column(String(GENERATION_VERSION_LENGTH), nullable=False)
    draft_template_version: Mapped[str] = mapped_column(
        String(GENERATION_VERSION_LENGTH), nullable=False
    )
    claim_template_version: Mapped[str] = mapped_column(
        String(GENERATION_VERSION_LENGTH), nullable=False
    )
    output_schema_version: Mapped[str] = mapped_column(
        String(GENERATION_VERSION_LENGTH), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at_utc: Mapped[str] = mapped_column(String(UTC_TIMESTAMP_LENGTH), nullable=False)
    updated_at_utc: Mapped[str] = mapped_column(String(UTC_TIMESTAMP_LENGTH), nullable=False)


Index(
    "uq_generation_runs_pending_snapshot_provider",
    GenerationRunRow.snapshot_id,
    GenerationRunRow.provider,
    unique=True,
    sqlite_where=text("status = 'pending'"),
)
Index("ix_generation_runs_case_created", GenerationRunRow.case_id, GenerationRunRow.created_at_utc)


class ValidationFindingRow(PersistenceBase):
    __tablename__ = "validation_findings"
    __table_args__ = (
        ForeignKeyConstraint(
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
        UniqueConstraint("run_id", "ordinal", name="uq_findings_run_ordinal"),
        CheckConstraint("length(id) = 36", name="ck_findings_id_length"),
        CheckConstraint("ordinal >= 0", name="ck_findings_ordinal"),
        CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low')",
            name="ck_findings_severity",
        ),
        CheckConstraint(
            "generation_blocked IN (0, 1) AND user_confirmation_required IN (0, 1)",
            name="ck_findings_boolean_values",
        ),
        CheckConstraint(
            "((severity IN ('critical', 'high')) AND generation_blocked = 1) "
            "OR ((severity IN ('medium', 'low')) AND generation_blocked = 0)",
            name="ck_findings_blocking_severity",
        ),
        CheckConstraint("length(rule_id) BETWEEN 3 AND 200", name="ck_findings_rule_id_length"),
        CheckConstraint(
            "length(field_path) BETWEEN 1 AND 200", name="ck_findings_field_path_length"
        ),
        CheckConstraint("length(code) BETWEEN 3 AND 200", name="ck_findings_code_length"),
        CheckConstraint(
            "length(safe_message) BETWEEN 1 AND 500", name="ck_findings_message_length"
        ),
        CheckConstraint(
            "length(created_at_utc) = 27 AND substr(created_at_utc, 27, 1) = 'Z'",
            name="ck_findings_created_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(UUID_LENGTH), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(UUID_LENGTH), nullable=False)
    case_id: Mapped[str] = mapped_column(String(UUID_LENGTH), nullable=False)
    snapshot_id: Mapped[str] = mapped_column(String(UUID_LENGTH), nullable=False)
    case_version: Mapped[int] = mapped_column(Integer, nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    rule_id: Mapped[str] = mapped_column(String(MAX_IDENTIFIER_LENGTH), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    field_path: Mapped[str] = mapped_column(String(MAX_IDENTIFIER_LENGTH), nullable=False)
    code: Mapped[str] = mapped_column(String(MAX_IDENTIFIER_LENGTH), nullable=False)
    safe_message: Mapped[str] = mapped_column(String(MAX_SHORT_TEXT_LENGTH), nullable=False)
    generation_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False)
    user_confirmation_required: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at_utc: Mapped[str] = mapped_column(String(UTC_TIMESTAMP_LENGTH), nullable=False)


Index("ix_validation_findings_run", ValidationFindingRow.run_id, ValidationFindingRow.ordinal)


class DocumentArtifactRow(PersistenceBase):
    __tablename__ = "document_artifacts"
    __table_args__ = (
        ForeignKeyConstraint(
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
        CheckConstraint("length(id) = 36", name="ck_artifacts_id_length"),
        CheckConstraint("kind = 'docx'", name="ck_artifacts_kind"),
        CheckConstraint("status IN ('pending', 'failed', 'completed')", name="ck_artifacts_status"),
        CheckConstraint(
            "relative_path IS NULL OR length(relative_path) BETWEEN 1 AND 500",
            name="ck_artifacts_relative_path_length",
        ),
        CheckConstraint(
            "sha256 IS NULL OR (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*')",
            name="ck_artifacts_sha256",
        ),
        CheckConstraint(
            "error_code IS NULL OR length(error_code) BETWEEN 3 AND 200",
            name="ck_artifacts_error_code_length",
        ),
        CheckConstraint(
            "(status = 'pending' AND relative_path IS NULL AND sha256 IS NULL "
            "AND error_code IS NULL) OR "
            "(status = 'failed' AND relative_path IS NULL AND sha256 IS NULL "
            "AND error_code IS NOT NULL) OR "
            "(status = 'completed' AND relative_path IS NOT NULL AND sha256 IS NOT NULL "
            "AND error_code IS NULL)",
            name="ck_artifacts_status_shape",
        ),
        CheckConstraint(
            "length(created_at_utc) = 27 AND substr(created_at_utc, 27, 1) = 'Z'",
            name="ck_artifacts_created_at",
        ),
        CheckConstraint(
            "length(updated_at_utc) = 27 AND substr(updated_at_utc, 27, 1) = 'Z'",
            name="ck_artifacts_updated_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(UUID_LENGTH), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(UUID_LENGTH), nullable=False)
    case_id: Mapped[str] = mapped_column(String(UUID_LENGTH), nullable=False)
    snapshot_id: Mapped[str] = mapped_column(String(UUID_LENGTH), nullable=False)
    case_version: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    relative_path: Mapped[str | None] = mapped_column(String(MAX_SHORT_TEXT_LENGTH))
    sha256: Mapped[str | None] = mapped_column(String(SHA256_LENGTH))
    error_code: Mapped[str | None] = mapped_column(String(MAX_IDENTIFIER_LENGTH))
    created_at_utc: Mapped[str] = mapped_column(String(UTC_TIMESTAMP_LENGTH), nullable=False)
    updated_at_utc: Mapped[str] = mapped_column(String(UTC_TIMESTAMP_LENGTH), nullable=False)


Index("ix_document_artifacts_run", DocumentArtifactRow.run_id, DocumentArtifactRow.created_at_utc)
