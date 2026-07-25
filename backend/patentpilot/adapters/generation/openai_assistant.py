"""Server-side OpenAI Responses API adapter for grounded Korean patent prose."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Mapping

from patentpilot.core.config import RuntimeSettings
from patentpilot.ports.generation import DraftGenerationError


class OpenAIRequestError(DraftGenerationError):
    """The external provider failed without exposing response or input content."""


class OpenAIContentAssistant:
    def __init__(self, settings: RuntimeSettings) -> None:
        if not settings.external_ai_enabled or settings.ai_provider != "openai":
            raise ValueError("OpenAI content assistance is not enabled.")
        if not settings.external_api_key:
            raise ValueError("OpenAI content assistance requires an API key.")
        self._api_key = settings.external_api_key
        self._model = settings.openai_model
        self._timeout = settings.openai_timeout_seconds

    def rewrite_sections(self, source: Mapping[str, object]) -> dict[str, str]:
        """Return only section prose; claims and source facts remain locally validated."""

        payload = {
            "model": self._model,
            "input": [
                {
                    "role": "system",
                    "content": (
                        "한국 특허 명세서 초안 편집자다. 제공된 사실만 사용해 한국어로 문장을 다듬는다. "
                        "수치, 특허번호, 실험결과, 선행기술, 법률 결론을 만들지 말고, "
                        "입력된 문구와 사실을 삭제하거나 범위를 넓히지 않는다. "
                        "JSON 객체 {sections:{section_id:string}}만 반환한다."
                    ),
                },
                {"role": "user", "content": json.dumps(source, ensure_ascii=False)},
            ],
            "text": {"format": {"type": "json_object"}},
            "max_output_tokens": 5000,
        }
        request = urllib.request.Request(
            "https://api.openai.com/v1/responses",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:  # noqa: S310
                body = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            raise OpenAIRequestError() from exc
        text = body.get("output_text")
        if not isinstance(text, str):
            chunks = [
                item.get("text")
                for output in body.get("output", [])
                if isinstance(output, dict)
                for item in output.get("content", [])
                if isinstance(item, dict)
            ]
            text = "".join(item for item in chunks if isinstance(item, str))
        try:
            parsed = json.loads(text)
            sections = parsed["sections"]
        except (TypeError, KeyError, json.JSONDecodeError) as exc:
            raise OpenAIRequestError() from exc
        if not isinstance(sections, dict) or any(
            not isinstance(key, str) or not isinstance(value, str) or not value.strip()
            for key, value in sections.items()
        ):
            raise OpenAIRequestError()
        return {key: value.strip() for key, value in sections.items()}
