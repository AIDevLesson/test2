"""Allowlisted public runtime response schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["ok"] = "ok"


class RuntimeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["ready"] = "ready"
    jurisdiction: Literal["KR"] = "KR"
    document_language: Literal["ko"] = "ko"
    ui_language: Literal["ko"] = "ko"
    ai_provider: Literal["mock"] = "mock"
    external_ai_enabled: Literal[False] = False
    outbound_network_enabled: Literal[False] = False
    application_outbound_guard_enabled: Literal[True] = True
    prior_art_status: Literal["not_searched"] = "not_searched"
