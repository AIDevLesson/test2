"""Fail-closed runtime configuration for the local MVP."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from typing import Literal

from pydantic import Field, ValidationError, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_PREFIX = "PATENTPILOT_"


class RuntimeConfigurationError(RuntimeError):
    """Raised without echoing an unsafe configuration value."""


class RuntimeSettings(BaseSettings):
    """Settings whose accepted values preserve the approved local-only boundary."""

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="forbid",
        frozen=True,
        validate_default=True,
        hide_input_in_errors=True,
    )

    env: Literal["development", "test", "production"] = "development"
    host: Literal["127.0.0.1"] = "127.0.0.1"
    port: int = Field(default=8000, ge=1024, le=65535)
    database_url: Literal["sqlite:///./local-data/patentpilot.db"] = (
        "sqlite:///./local-data/patentpilot.db"
    )
    artifact_dir: Literal["./artifacts"] = "./artifacts"
    output_dir: Literal["./outputs"] = "./outputs"
    ai_provider: Literal["mock", "openai"] = "mock"
    external_ai_enabled: bool = False
    outbound_network_enabled: bool = False
    external_api_key: str | None = None
    openai_model: Literal["gpt-4.1-mini", "gpt-4.1"] = "gpt-4.1-mini"
    openai_timeout_seconds: int = Field(default=60, ge=10, le=120)
    allowed_hosts: list[str] = Field(default_factory=lambda: ["127.0.0.1", "localhost"])
    allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ]
    )
    log_level: Literal["INFO", "WARNING", "ERROR"] = "INFO"
    jurisdiction: Literal["KR"] = "KR"
    ui_language: Literal["ko"] = "ko"
    output_language: Literal["ko"] = "ko"
    prior_art_status: Literal["not_searched"] = "not_searched"

    @field_validator("allowed_hosts")
    @classmethod
    def validate_allowed_hosts(cls, value: list[str]) -> list[str]:
        if set(value) != {"127.0.0.1", "localhost"} or len(value) != 2:
            raise ValueError("Only the approved loopback hosts are allowed.")
        return value

    @field_validator("allowed_origins")
    @classmethod
    def validate_allowed_origins(cls, value: list[str]) -> list[str]:
        expected = {
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        }
        if set(value) != expected or len(value) != 2:
            raise ValueError("Only the approved loopback development origins are allowed.")
        return value

    @field_validator("external_api_key")
    @classmethod
    def validate_external_api_key(cls, value: str | None) -> str | None:
        if value is not None and len(value.strip()) < 20:
            raise ValueError("The external API key is invalid.")
        return value

    @field_validator("external_ai_enabled")
    @classmethod
    def validate_external_ai_enabled(cls, value: bool, info: ValidationInfo) -> bool:
        if value and info.data.get("ai_provider") != "openai":
            raise ValueError("External AI requires the OpenAI provider.")
        return value

    @field_validator("outbound_network_enabled")
    @classmethod
    def validate_outbound_network_enabled(cls, value: bool, info: ValidationInfo) -> bool:
        if value and not info.data.get("external_ai_enabled", False):
            raise ValueError("Outbound network requires external AI to be enabled.")
        return value

    @field_validator("external_api_key")
    @classmethod
    def validate_external_api_key_required(
        cls, value: str | None, info: ValidationInfo
    ) -> str | None:
        if info.data.get("external_ai_enabled", False) and not value:
            raise ValueError("External AI requires an API key.")
        return value


_KNOWN_ENVIRONMENT_NAMES = {
    f"{ENV_PREFIX}{field_name.upper()}" for field_name in RuntimeSettings.model_fields
}


def _validate_environment_names(environ: Mapping[str, str]) -> None:
    prefixed_names = [name for name in environ if name.upper().startswith(ENV_PREFIX)]
    normalized_names = [name.upper() for name in prefixed_names]
    if len(normalized_names) != len(set(normalized_names)):
        raise RuntimeConfigurationError("PatentPilot runtime configuration is invalid.")
    if set(normalized_names) - _KNOWN_ENVIRONMENT_NAMES:
        raise RuntimeConfigurationError("PatentPilot runtime configuration is invalid.")


def load_settings(environ: Mapping[str, str] | None = None) -> RuntimeSettings:
    """Load settings after checking the PATENTPILOT_ namespace without leaking values."""

    active_environment = os.environ if environ is None else environ
    _validate_environment_names(active_environment)
    try:
        if environ is None:
            return RuntimeSettings()
        values: dict[str, object] = {
            name[len(ENV_PREFIX) :].lower(): value
            for name, value in environ.items()
            if name.upper().startswith(ENV_PREFIX)
        }
        for field_name in ("allowed_hosts", "allowed_origins"):
            raw_value = values.get(field_name)
            if isinstance(raw_value, str):
                values[field_name] = json.loads(raw_value)
        return RuntimeSettings.model_validate(values)
    except (ValidationError, ValueError, TypeError):
        raise RuntimeConfigurationError("PatentPilot runtime configuration is invalid.") from None
