"""Canonical, integrity-checked serialization for immutable domain payloads."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime

from patentpilot.domain.inputs import InputSnapshot
from patentpilot.ports.persistence import PersistenceIntegrityError
from pydantic import BaseModel, ValidationError

# Domain field limits are character based; four-byte Unicode at every allowed
# character still fits this persistence boundary without silently narrowing the
# already accepted InputSnapshot contract.
MAX_SNAPSHOT_JSON_BYTES = 24_000_000


def canonical_model_json(model: BaseModel) -> str:
    payload = model.model_dump(mode="json")
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    if len(encoded.encode("utf-8")) > MAX_SNAPSHOT_JSON_BYTES:
        raise PersistenceIntegrityError()
    return encoded


def payload_sha256(payload_json: str) -> str:
    return hashlib.sha256(payload_json.encode("utf-8")).hexdigest()


def serialize_snapshot(snapshot: InputSnapshot) -> tuple[str, str]:
    payload_json = canonical_model_json(snapshot)
    return payload_json, payload_sha256(payload_json)


def deserialize_snapshot(payload_json: str, expected_sha256: str) -> InputSnapshot:
    if len(payload_json.encode("utf-8")) > MAX_SNAPSHOT_JSON_BYTES:
        raise PersistenceIntegrityError()
    if payload_sha256(payload_json) != expected_sha256:
        raise PersistenceIntegrityError()
    try:
        snapshot = InputSnapshot.model_validate_json(payload_json)
    except (ValidationError, ValueError, TypeError):
        raise PersistenceIntegrityError() from None
    if canonical_model_json(snapshot) != payload_json:
        raise PersistenceIntegrityError()
    return snapshot


def datetime_to_storage(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise PersistenceIntegrityError()
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def datetime_from_storage(value: str) -> datetime:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=UTC)
    except (TypeError, ValueError):
        raise PersistenceIntegrityError() from None
    if datetime_to_storage(parsed) != value:
        raise PersistenceIntegrityError()
    return parsed
