from __future__ import annotations

import builtins
import socket
from collections.abc import Callable

import pytest
from patentpilot.adapters.chemistry import RdkitChemistryService
from patentpilot.domain.inputs import InputSnapshot
from patentpilot.domain.structures import RenderedPng, ValidStructureAssessment

SnapshotFactory = Callable[..., InputSnapshot]


def test_assessment_and_depiction_need_no_filesystem_or_network(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def deny_open(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("filesystem access is outside chemistry adapter scope")

    def deny_connect(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("network access is outside chemistry adapter scope")

    monkeypatch.setattr(builtins, "open", deny_open)
    monkeypatch.setattr(socket.socket, "connect", deny_connect)
    monkeypatch.setattr(socket, "getaddrinfo", deny_connect)

    snapshot = chemistry_snapshot_factory("c1ccccc1")
    assessment = chemistry_service.assess(snapshot)
    assert isinstance(assessment, ValidStructureAssessment)
    depiction = chemistry_service.depict_png(snapshot, assessment)
    assert isinstance(depiction, RenderedPng)


def test_adapter_surface_has_no_generation_enumeration_or_claim_methods() -> None:
    public_names = {name for name in dir(RdkitChemistryService) if not name.startswith("_")}

    assert {"assess", "depict_png", "tool_version"} <= public_names
    assert (
        not {
            "generate",
            "enumerate",
            "search",
            "synthesize",
            "draft_claims",
            "assess_patentability",
        }
        & public_names
    )
