from __future__ import annotations

import pytest
from patentpilot.core.config import RuntimeConfigurationError, load_settings
from patentpilot.main import create_app


def test_default_settings_are_local_and_mock_only() -> None:
    settings = load_settings({})

    assert settings.host == "127.0.0.1"
    assert settings.ai_provider == "mock"
    assert settings.external_ai_enabled is False
    assert settings.outbound_network_enabled is False
    assert settings.jurisdiction == "KR"
    assert settings.output_language == "ko"
    assert settings.prior_art_status == "not_searched"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("PATENTPILOT_EXTERNAL_AI_ENABLED", "true"),
        ("PATENTPILOT_OUTBOUND_NETWORK_ENABLED", "true"),
        ("PATENTPILOT_HOST", "0.0.0.0"),  # noqa: S104 - unsafe input under test
        ("PATENTPILOT_HOST", "localhost"),
        ("PATENTPILOT_PORT", "80"),
    ],
)
def test_unsafe_configuration_is_rejected(name: str, value: str) -> None:
    with pytest.raises(RuntimeConfigurationError) as caught:
        load_settings({name: value})

    assert str(caught.value) == "PatentPilot runtime configuration is invalid."
    assert value not in str(caught.value)


def test_unknown_prefixed_environment_name_is_rejected_without_value() -> None:
    secret_like_value = "do-not-echo-this-value"  # noqa: S105 - redaction sentinel

    with pytest.raises(RuntimeConfigurationError) as caught:
        load_settings({"PATENTPILOT_UNKNOWN_SETTING": secret_like_value})

    assert secret_like_value not in str(caught.value)


def test_openai_configuration_requires_all_explicit_gates_and_preserves_key() -> None:
    settings = load_settings(
        {
            "PATENTPILOT_AI_PROVIDER": "openai",
            "PATENTPILOT_EXTERNAL_AI_ENABLED": "true",
            "PATENTPILOT_OUTBOUND_NETWORK_ENABLED": "true",
            "PATENTPILOT_EXTERNAL_API_KEY": "sk-test-key-with-more-than-20-chars",
        }
    )

    assert settings.ai_provider == "openai"
    assert settings.external_ai_enabled is True
    assert settings.outbound_network_enabled is True
    assert settings.external_api_key == "sk-test-key-with-more-than-20-chars"


def test_json_encoded_loopback_lists_match_environment_source_behavior() -> None:
    settings = load_settings(
        {
            "PATENTPILOT_ALLOWED_HOSTS": '["127.0.0.1","localhost"]',
            "PATENTPILOT_ALLOWED_ORIGINS": ('["http://127.0.0.1:5173","http://localhost:5173"]'),
        }
    )

    assert settings.allowed_hosts == ["127.0.0.1", "localhost"]
    assert settings.allowed_origins == [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]


def test_application_factory_rejects_unsafe_process_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PATENTPILOT_EXTERNAL_AI_ENABLED", "true")

    with pytest.raises(RuntimeConfigurationError):
        create_app()
